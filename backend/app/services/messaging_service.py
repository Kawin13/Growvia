"""Real-time messaging, WebSocket hub, attachment validation, read receipts & rate limits."""
import hashlib
import logging
import time
import uuid
from collections import defaultdict
from datetime import UTC, datetime
from pathlib import Path

from fastapi import WebSocket
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.exceptions import BadRequestError, ForbiddenError, NotFoundError
from app.core.rate_limit import RateLimitExceededError
from app.core.redis import init_redis
from app.models.messaging import ChatAttachment, Conversation, Message
from app.models.profile import Profile
from app.models.safety import SkillSession
from app.models.user import User
from app.repositories.request_repository import RequestRepository
from app.schemas.common import PaginatedResponse
from app.schemas.requests import PeerSummary
from app.schemas.sessions_messaging import (
    ChatAttachmentPublic,
    ConversationCreate,
    ConversationPublic,
    MessageCreate,
    MessagePublic,
)
from app.utils.pagination import compute_total_pages

logger = logging.getLogger("growvia.ws")

MAX_ATTACHMENT_BYTES = 5 * 1024 * 1024  # 5 MB
ALLOWED_MIME_EXTENSIONS: dict[str, set[str]] = {
    "image/png": {".png"},
    "image/jpeg": {".jpg", ".jpeg"},
    "image/webp": {".webp"},
    "application/pdf": {".pdf"},
    "text/plain": {".txt", ".md"},
}

_ws_message_buckets: dict[str, list[float]] = defaultdict(list)


def reset_ws_rate_limits() -> None:
    _ws_message_buckets.clear()


def _validate_magic_bytes(content_type: str, data: bytes) -> bool:
    if content_type == "image/png":
        return data.startswith(b"\x89PNG\r\n\x1a\n")
    if content_type == "image/jpeg":
        return data.startswith(b"\xff\xd8\xff")
    if content_type == "image/webp":
        return len(data) >= 12 and data[:4] == b"RIFF" and data[8:12] == b"WEBP"
    if content_type == "application/pdf":
        return data.startswith(b"%PDF-")
    if content_type == "text/plain":
        try:
            data.decode("utf-8")
            return True
        except UnicodeDecodeError:
            return False
    return False


class ConnectionManager:
    """In-process WebSocket connection hub keyed by conversation & user ID."""

    def __init__(self) -> None:
        self._by_conversation: dict[uuid.UUID, dict[WebSocket, uuid.UUID]] = defaultdict(dict)

    async def connect(
        self, conversation_id: uuid.UUID, user_id: uuid.UUID, websocket: WebSocket
    ) -> None:
        await websocket.accept()
        self._by_conversation[conversation_id][websocket] = user_id

    def disconnect(self, conversation_id: uuid.UUID, websocket: WebSocket) -> None:
        conns = self._by_conversation.get(conversation_id)
        if conns is None:
            return
        conns.pop(websocket, None)
        if not conns:
            self._by_conversation.pop(conversation_id, None)

    async def broadcast_json(self, conversation_id: uuid.UUID, payload: dict) -> None:
        conns = list(self._by_conversation.get(conversation_id, {}).items())
        for ws, _uid in conns:
            try:
                await ws.send_json(payload)
            except Exception as exc:  # noqa: BLE001
                logger.debug("ws_send_failed", extra={"error": str(exc)})
                self.disconnect(conversation_id, ws)


ws_manager = ConnectionManager()


async def enforce_message_rate_limit(user_id: uuid.UUID, limit: int = 30, window: int = 60) -> None:
    """Rate-limit chat message sends per user across Redis and memory fallback."""
    key = f"rl:msg:{user_id}"
    try:
        redis = await init_redis()
        count = await redis.incr(key)
        if count == 1:
            await redis.expire(key, window)
        if count > limit:
            ttl = await redis.ttl(key)
            raise RateLimitExceededError(retry_after=max(int(ttl or window), 1))
        return
    except RateLimitExceededError:
        raise
    except Exception:  # noqa: BLE001
        pass

    now = time.monotonic()
    cutoff = now - window
    recent = [ts for ts in _ws_message_buckets[key] if ts > cutoff]
    if len(recent) >= limit:
        _ws_message_buckets[key] = recent
        raise RateLimitExceededError(retry_after=window)
    recent.append(now)
    _ws_message_buckets[key] = recent


def _to_peer(account: Profile | User | None) -> PeerSummary | None:
    if account is None:
        return None
    return PeerSummary(
        id=account.id,
        username=account.username,
        full_name=account.full_name,
        avatar_url=account.avatar_url,
        college_name=account.college_name,
        college_verified=account.college_verified,
    )


class MessagingService:
    """Manages conversations, message persistence, read receipts, attachments & blocks."""

    def __init__(self, session: AsyncSession) -> None:
        self.session = session
        self.repo = RequestRepository(session)

    def _model_cls(self) -> type[Profile] | type[User]:
        return Profile if get_settings().SUPABASE_URL else User

    async def _get_account(self, user_id: uuid.UUID) -> Profile | User | None:
        peers = await self.repo.get_peers_map(self._model_cls(), [user_id])
        return peers.get(user_id)

    async def _require_conversation_participant(
        self, actor: Profile | User, conversation_id: uuid.UUID
    ) -> Conversation:
        conv = (
            await self.session.execute(
                select(Conversation).where(Conversation.id == conversation_id)
            )
        ).scalar_one_or_none()
        if conv is None:
            raise NotFoundError("Conversation not found.")
        if actor.id not in (conv.participant_a_id, conv.participant_b_id):
            raise ForbiddenError("You are not a participant of this conversation.")
        return conv

    async def create_or_get_conversation(
        self, actor: Profile | User, payload: ConversationCreate
    ) -> ConversationPublic:
        if not actor.is_active or actor.is_suspended:
            raise ForbiddenError("Account is inactive or suspended.")
        if payload.peer_id == actor.id:
            raise BadRequestError("Cannot start a conversation with yourself.")

        peer = await self._get_account(payload.peer_id)
        if peer is None or not peer.is_active or peer.is_suspended:
            raise NotFoundError("Peer account not found or unavailable.")
        if await self.repo.are_blocked(actor.id, peer.id):
            raise ForbiddenError("Cannot message a blocked user.")

        if payload.kind == "session":
            if payload.session_id is None:
                raise BadRequestError("session_id is required for session conversations.")
            sess = (
                await self.session.execute(
                    select(SkillSession).where(SkillSession.id == payload.session_id)
                )
            ).scalar_one_or_none()
            if sess is None or actor.id not in (sess.mentor_id, sess.learner_id):
                raise ForbiddenError("Only session participants can open this conversation.")
            existing = (
                await self.session.execute(
                    select(Conversation).where(Conversation.session_id == payload.session_id)
                )
            ).scalar_one_or_none()
        else:
            existing = (
                await self.session.execute(
                    select(Conversation).where(
                        Conversation.kind == "direct",
                        or_(
                            (Conversation.participant_a_id == actor.id)
                            & (Conversation.participant_b_id == peer.id),
                            (Conversation.participant_a_id == peer.id)
                            & (Conversation.participant_b_id == actor.id),
                        ),
                    )
                )
            ).scalar_one_or_none()

        if existing is None:
            existing = Conversation(
                kind=payload.kind,
                participant_a_id=actor.id,
                participant_b_id=peer.id,
                session_id=payload.session_id,
            )
            self.session.add(existing)
            await self.session.commit()
            await self.session.refresh(existing)

        return (await self._build_conversation_public(actor.id, [existing]))[0]

    async def _build_conversation_public(
        self, viewer_id: uuid.UUID, convs: list[Conversation]
    ) -> list[ConversationPublic]:
        if not convs:
            return []
        peer_ids = [
            c.participant_b_id if c.participant_a_id == viewer_id else c.participant_a_id
            for c in convs
        ]
        peers = await self.repo.get_peers_map(self._model_cls(), peer_ids)

        conv_ids = [c.id for c in convs]
        unread_rows = (
            await self.session.execute(
                select(Message.conversation_id, func.count(Message.id))
                .where(
                    Message.conversation_id.in_(set(conv_ids)),
                    Message.sender_id != viewer_id,
                    Message.is_read.is_(False),
                )
                .group_by(Message.conversation_id)
            )
        ).all()
        unread_map = {cid: int(cnt) for cid, cnt in unread_rows}

        result: list[ConversationPublic] = []
        for conv in convs:
            other_id = (
                conv.participant_b_id
                if conv.participant_a_id == viewer_id
                else conv.participant_a_id
            )
            last_msg = (
                await self.session.execute(
                    select(Message)
                    .where(Message.conversation_id == conv.id)
                    .order_by(Message.created_at.desc())
                    .limit(1)
                )
            ).scalar_one_or_none()
            preview = None
            if last_msg is not None:
                preview = (
                    last_msg.body
                    if last_msg.body.strip()
                    else (
                        f"Attachment: {last_msg.attachment_name}"
                        if last_msg.attachment_name
                        else None
                    )
                )

            result.append(
                ConversationPublic(
                    id=conv.id,
                    kind=conv.kind,  # type: ignore[arg-type]
                    participant_a_id=conv.participant_a_id,
                    participant_b_id=conv.participant_b_id,
                    peer=_to_peer(peers.get(other_id)),
                    session_id=conv.session_id,
                    last_message_at=conv.last_message_at,
                    last_message_preview=preview,
                    unread_count=unread_map.get(conv.id, 0),
                    created_at=conv.created_at,
                )
            )
        return result

    async def list_conversations(self, actor: Profile | User) -> list[ConversationPublic]:
        blocked = await self.repo.get_blocked_ids(actor.id)
        rows = (
            await self.session.execute(
                select(Conversation)
                .where(
                    or_(
                        Conversation.participant_a_id == actor.id,
                        Conversation.participant_b_id == actor.id,
                    )
                )
                .order_by(Conversation.last_message_at.desc(), Conversation.created_at.desc())
            )
        ).scalars().all()
        visible = [
            c
            for c in rows
            if (c.participant_b_id if c.participant_a_id == actor.id else c.participant_a_id)
            not in blocked
        ]
        return await self._build_conversation_public(actor.id, list(visible))

    async def list_messages(
        self,
        actor: Profile | User,
        conversation_id: uuid.UUID,
        *,
        page: int = 1,
        page_size: int = 50,
    ) -> PaginatedResponse[MessagePublic]:
        conv = await self._require_conversation_participant(actor, conversation_id)
        base = select(Message).where(Message.conversation_id == conv.id)
        total = int(
            (await self.session.execute(select(func.count()).select_from(base.subquery())))
            .scalar_one()
        )
        rows = list(
            (
                await self.session.execute(
                    base.order_by(Message.created_at.asc())
                    .offset((page - 1) * page_size)
                    .limit(page_size)
                )
            )
            .scalars()
            .all()
        )
        peers = await self.repo.get_peers_map(
            self._model_cls(), [conv.participant_a_id, conv.participant_b_id]
        )
        items = [
            MessagePublic(
                id=m.id,
                conversation_id=m.conversation_id,
                sender_id=m.sender_id,
                sender=_to_peer(peers.get(m.sender_id)),
                body=m.body,
                attachment_id=m.attachment_id,
                attachment_url=m.attachment_url,
                attachment_name=m.attachment_name,
                attachment_mime=m.attachment_mime,
                attachment_size_bytes=m.attachment_size_bytes,
                is_read=m.is_read,
                read_at=m.read_at,
                created_at=m.created_at,
            )
            for m in rows
        ]
        return PaginatedResponse[MessagePublic](
            items=items,
            total=total,
            page=page,
            page_size=page_size,
            total_pages=compute_total_pages(total, page_size),
        )

    async def upload_attachment(
        self,
        actor: Profile | User,
        *,
        conversation_id: uuid.UUID,
        filename: str,
        content_type: str,
        data: bytes,
    ) -> ChatAttachmentPublic:
        if not actor.is_active or actor.is_suspended:
            raise ForbiddenError("Account is inactive or suspended.")
        conv = await self._require_conversation_participant(actor, conversation_id)
        other_id = (
            conv.participant_b_id if conv.participant_a_id == actor.id else conv.participant_a_id
        )
        if await self.repo.are_blocked(actor.id, other_id):
            raise ForbiddenError("Cannot send attachments to a blocked user.")

        if not data or len(data) > MAX_ATTACHMENT_BYTES:
            raise BadRequestError("Attachment must be non-empty and at most 5 MB.")

        clean_mime = content_type.split(";")[0].strip().lower()
        allowed_exts = ALLOWED_MIME_EXTENSIONS.get(clean_mime)
        if allowed_exts is None:
            raise BadRequestError(
                "Unsupported attachment type. Allowed: PNG, JPEG, WebP, PDF, TXT/MD."
            )

        safe_name = Path(filename or "attachment").name.strip() or "attachment"
        ext = Path(safe_name).suffix.lower()
        if ext not in allowed_exts:
            raise BadRequestError(
                f"File extension '{ext}' does not match content type '{clean_mime}'."
            )

        if not _validate_magic_bytes(clean_mime, data):
            raise BadRequestError("Uploaded file content failed magic-byte validation.")

        digest = hashlib.sha256(data).hexdigest()
        att = ChatAttachment(
            uploader_id=actor.id,
            conversation_id=conv.id,
            filename=safe_name[:255],
            content_type=clean_mime,
            size_bytes=len(data),
            sha256=digest,
            data=data,
        )
        self.session.add(att)
        await self.session.commit()
        await self.session.refresh(att)
        return ChatAttachmentPublic(
            id=att.id,
            filename=att.filename,
            content_type=att.content_type,
            size_bytes=att.size_bytes,
            attachment_url=f"/api/v1/messages/attachments/{att.id}",
        )

    async def get_attachment_for_participant(
        self, actor: Profile | User, attachment_id: uuid.UUID
    ) -> ChatAttachment:
        att = (
            await self.session.execute(
                select(ChatAttachment).where(ChatAttachment.id == attachment_id)
            )
        ).scalar_one_or_none()
        if att is None:
            raise NotFoundError("Attachment not found.")
        await self._require_conversation_participant(actor, att.conversation_id)
        return att

    async def send_message(
        self,
        actor: Profile | User,
        conversation_id: uuid.UUID,
        payload: MessageCreate,
    ) -> MessagePublic:
        if not actor.is_active or actor.is_suspended:
            raise ForbiddenError("Account is inactive or suspended.")

        conv = await self._require_conversation_participant(actor, conversation_id)
        recipient_id = (
            conv.participant_b_id if conv.participant_a_id == actor.id else conv.participant_a_id
        )
        recipient = await self._get_account(recipient_id)
        if recipient is None or not recipient.is_active or recipient.is_suspended:
            raise ForbiddenError("Recipient account is unavailable or suspended.")
        if await self.repo.are_blocked(actor.id, recipient_id):
            raise ForbiddenError("Cannot message a blocked user.")

        await enforce_message_rate_limit(actor.id)

        clean_body = payload.body.strip()
        if not clean_body and payload.attachment_id is None:
            raise BadRequestError("Message cannot be empty without an attachment.")

        att: ChatAttachment | None = None
        if payload.attachment_id is not None:
            att = (
                await self.session.execute(
                    select(ChatAttachment).where(
                        ChatAttachment.id == payload.attachment_id,
                        ChatAttachment.conversation_id == conv.id,
                        ChatAttachment.uploader_id == actor.id,
                    )
                )
            ).scalar_one_or_none()
            if att is None:
                raise BadRequestError("Invalid or unauthorized attachment reference.")

        now = datetime.now(UTC)
        msg = Message(
            conversation_id=conv.id,
            sender_id=actor.id,
            body=clean_body,
            attachment_id=att.id if att else None,
            attachment_url=f"/api/v1/messages/attachments/{att.id}" if att else None,
            attachment_name=att.filename if att else None,
            attachment_mime=att.content_type if att else None,
            attachment_size_bytes=att.size_bytes if att else None,
            is_read=False,
        )
        self.session.add(msg)
        conv.last_message_at = now
        await self.session.flush()

        notif_body = (
            clean_body[:160]
            if clean_body
            else f"Sent attachment: {att.filename if att else ''}"
        )
        await self.repo.add_notification(
            user_id=recipient_id,
            event_type="new_message",
            title=f"New message from {actor.full_name}",
            body=notif_body,
            entity_type="conversation",
            entity_id=conv.id,
        )
        await self.session.commit()
        await self.session.refresh(msg)

        msg_public = MessagePublic(
            id=msg.id,
            conversation_id=msg.conversation_id,
            sender_id=msg.sender_id,
            sender=_to_peer(actor),
            body=msg.body,
            attachment_id=msg.attachment_id,
            attachment_url=msg.attachment_url,
            attachment_name=msg.attachment_name,
            attachment_mime=msg.attachment_mime,
            attachment_size_bytes=msg.attachment_size_bytes,
            is_read=msg.is_read,
            read_at=msg.read_at,
            created_at=msg.created_at,
        )
        await ws_manager.broadcast_json(
            conv.id,
            {"type": "message", "message": msg_public.model_dump(mode="json")},
        )
        return msg_public

    async def mark_conversation_read(
        self, actor: Profile | User, conversation_id: uuid.UUID
    ) -> int:
        from sqlalchemy import update

        conv = await self._require_conversation_participant(actor, conversation_id)
        now = datetime.now(UTC)
        res = await self.session.execute(
            update(Message)
            .where(
                Message.conversation_id == conv.id,
                Message.sender_id != actor.id,
                Message.is_read.is_(False),
            )
            .values(is_read=True, read_at=now)
        )
        await self.session.commit()
        updated = int(res.rowcount or 0)
        if updated > 0:
            await ws_manager.broadcast_json(
                conv.id,
                {
                    "type": "read",
                    "conversation_id": str(conv.id),
                    "reader_id": str(actor.id),
                    "read_at": now.isoformat(),
                },
            )
        return updated

    async def get_unread_message_count(self, actor: Profile | User) -> int:
        conv_ids = (
            await self.session.execute(
                select(Conversation.id).where(
                    or_(
                        Conversation.participant_a_id == actor.id,
                        Conversation.participant_b_id == actor.id,
                    )
                )
            )
        ).scalars().all()
        if not conv_ids:
            return 0
        return int(
            (
                await self.session.execute(
                    select(func.count(Message.id)).where(
                        Message.conversation_id.in_(set(conv_ids)),
                        Message.sender_id != actor.id,
                        Message.is_read.is_(False),
                    )
                )
            ).scalar_one()
        )

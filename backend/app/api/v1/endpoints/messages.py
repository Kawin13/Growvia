"""Real-time WebSocket & REST messaging, read receipts & validated attachment endpoints."""
import uuid
from typing import Annotated

from fastapi import (
    APIRouter,
    Depends,
    File,
    Query,
    UploadFile,
    WebSocket,
    WebSocketDisconnect,
    status,
)
from fastapi.responses import Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.api.deps import get_current_user, get_user_from_token_string
from app.core.database import get_db
from app.core.exceptions import AppException
from app.models.profile import Profile
from app.models.user import User
from app.schemas.common import MessageResponse, PaginatedResponse
from app.schemas.requests import ContentReportCreate, ContentReportPublic
from app.schemas.sessions_messaging import (
    ChatAttachmentPublic,
    ConversationCreate,
    ConversationPublic,
    MessageCreate,
    MessagePublic,
)
from app.services.messaging_service import MessagingService, ws_manager
from app.services.request_service import RequestService

router = APIRouter(prefix="/messages", tags=["Messaging"])


@router.get(
    "/conversations",
    response_model=list[ConversationPublic],
    summary="List conversations for the authenticated student with unread counts",
)
async def list_conversations(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> list[ConversationPublic]:
    return await MessagingService(db).list_conversations(current_user)


@router.post(
    "/conversations",
    response_model=ConversationPublic,
    summary="Create or open a direct or session conversation",
)
async def create_or_get_conversation(
    payload: ConversationCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ConversationPublic:
    return await MessagingService(db).create_or_get_conversation(current_user, payload)


@router.get(
    "/unread-count",
    response_model=dict[str, int],
    summary="Total unread message count across all conversations",
)
async def unread_message_count(
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> dict[str, int]:
    count = await MessagingService(db).get_unread_message_count(current_user)
    return {"unread_count": count}


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=PaginatedResponse[MessagePublic],
    summary="Paginated message history for an authorized conversation",
)
async def list_messages(
    conversation_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
    page: int = Query(default=1, ge=1, le=500),
    page_size: int = Query(default=50, ge=1, le=100),
) -> PaginatedResponse[MessagePublic]:
    return await MessagingService(db).list_messages(
        current_user, conversation_id, page=page, page_size=page_size
    )


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=MessagePublic,
    status_code=status.HTTP_201_CREATED,
    summary="Persist & broadcast a message over REST + WebSocket hub",
)
async def send_message_rest(
    conversation_id: uuid.UUID,
    payload: MessageCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessagePublic:
    return await MessagingService(db).send_message(current_user, conversation_id, payload)


@router.post(
    "/conversations/{conversation_id}/read",
    response_model=MessageResponse,
    summary="Mark all incoming messages in a conversation as read",
)
async def mark_conversation_read(
    conversation_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> MessageResponse:
    count = await MessagingService(db).mark_conversation_read(current_user, conversation_id)
    return MessageResponse(message=f"Marked {count} messages as read.")


@router.post(
    "/conversations/{conversation_id}/attachments",
    response_model=ChatAttachmentPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Upload and validate a file attachment (max 5 MB; PNG/JPEG/WebP/PDF/TXT)",
)
async def upload_attachment(
    conversation_id: uuid.UUID,
    file: Annotated[UploadFile, File()],
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ChatAttachmentPublic:
    data = await file.read()
    return await MessagingService(db).upload_attachment(
        current_user,
        conversation_id=conversation_id,
        filename=file.filename or "attachment",
        content_type=file.content_type or "application/octet-stream",
        data=data,
    )


@router.get(
    "/attachments/{attachment_id}",
    summary="Download a conversation attachment (participants only)",
)
async def download_attachment(
    attachment_id: uuid.UUID,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> Response:
    att = await MessagingService(db).get_attachment_for_participant(current_user, attachment_id)
    return Response(
        content=att.data,
        media_type=att.content_type,
        headers={
            "Content-Disposition": f'attachment; filename="{att.filename}"',
            "X-Content-Type-Options": "nosniff",
        },
    )


@router.post(
    "/{message_id}/report",
    response_model=ContentReportPublic,
    status_code=status.HTTP_201_CREATED,
    summary="Report a chat message to Growvia moderation (conversation participants only)",
)
async def report_chat_message(
    message_id: uuid.UUID,
    payload: ContentReportCreate,
    current_user: Annotated[User | Profile, Depends(get_current_user)],
    db: Annotated[AsyncSession, Depends(get_db)],
) -> ContentReportPublic:
    return await RequestService(db).report_target(
        current_user,
        target_type="message",
        target_id=message_id,
        payload=payload,
    )


@router.websocket("/ws/{conversation_id}")
async def conversation_websocket(
    websocket: WebSocket,
    conversation_id: uuid.UUID,
    db: Annotated[AsyncSession, Depends(get_db)],
    token: str | None = Query(default=None),
) -> None:
    """Authenticated real-time WebSocket endpoint for a specific conversation."""
    raw_token = token
    if not raw_token:
        auth_header = websocket.headers.get("authorization", "")
        if auth_header.lower().startswith("bearer "):
            raw_token = auth_header[7:].strip()

    if not raw_token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Missing auth token")
        return

    try:
        actor = await get_user_from_token_string(raw_token, db)
        svc = MessagingService(db)
        if not actor.is_active or actor.is_suspended:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="Account inactive")
            return
        conv = await svc._require_conversation_participant(actor, conversation_id)
        other_id = (
            conv.participant_b_id if conv.participant_a_id == actor.id else conv.participant_a_id
        )
        if await svc.repo.are_blocked(actor.id, other_id):
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason="User blocked")
            return
    except AppException as exc:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION, reason=exc.message[:100])
        return

    await ws_manager.connect(conversation_id, actor.id, websocket)
    try:
        while True:
            payload = await websocket.receive_json()
            msg_type = payload.get("type", "message")
            if msg_type == "ping":
                await websocket.send_json({"type": "pong"})
                continue
            if msg_type == "read":
                await svc.mark_conversation_read(actor, conversation_id)
                continue

            try:
                att_raw = payload.get("attachment_id")
                att_uuid = uuid.UUID(str(att_raw)) if att_raw else None
                body_text = str(payload.get("body", ""))
                await svc.send_message(
                    actor,
                    conversation_id,
                    MessageCreate(body=body_text, attachment_id=att_uuid),
                )
            except (AppException, ValueError) as exc:
                code = exc.code if isinstance(exc, AppException) else "INVALID_PAYLOAD"
                message = exc.message if isinstance(exc, AppException) else str(exc)
                await websocket.send_json(
                    {"type": "error", "code": code, "message": message}
                )
    except WebSocketDisconnect:
        ws_manager.disconnect(conversation_id, websocket)
    except Exception:  # noqa: BLE001
        ws_manager.disconnect(conversation_id, websocket)

"""Idempotent Phase 4 skill categories and skills catalogue seed script.

Run with:
    python -m app.seeds.phase4_catalog
"""
import asyncio
from dataclasses import dataclass

from sqlalchemy import func, select

from app.core.database import get_session_factory
from app.models.skill import Skill, SkillCategory


@dataclass(frozen=True)
class CategorySeed:
    slug: str
    name: str
    description: str
    display_order: int


@dataclass(frozen=True)
class SkillSeed:
    slug: str
    name: str
    category_slug: str
    description: str


CATEGORIES: tuple[CategorySeed, ...] = (
    CategorySeed(
        slug="programming",
        name="Programming",
        description="Core programming languages, algorithms, data structures, and software craft.",
        display_order=1,
    ),
    CategorySeed(
        slug="ai-ml",
        name="AI and Machine Learning",
        description="Machine learning, deep learning, LLMs, and applied AI engineering.",
        display_order=2,
    ),
    CategorySeed(
        slug="data-science",
        name="Data Science",
        description="Data analytics, visualization, statistics, and SQL exploration.",
        display_order=3,
    ),
    CategorySeed(
        slug="web-development",
        name="Web Development",
        description=(
            "Frontend frameworks, backend APIs, TypeScript, and full-stack web engineering."
        ),
        display_order=4,
    ),
    CategorySeed(
        slug="mobile-development",
        name="Mobile Development",
        description="Cross-platform and native Android/iOS mobile app development.",
        display_order=5,
    ),
    CategorySeed(
        slug="ui-ux-design",
        name="UI/UX Design",
        description="Interface design, Figma prototyping, user research, and product design.",
        display_order=6,
    ),
    CategorySeed(
        slug="database-management",
        name="Database Management",
        description="Relational and NoSQL database design, indexing, migrations, and tuning.",
        display_order=7,
    ),
    CategorySeed(
        slug="cloud-devops",
        name="Cloud and DevOps",
        description="Containers, Kubernetes, CI/CD, Linux automation, and cloud infrastructure.",
        display_order=8,
    ),
    CategorySeed(
        slug="cybersecurity",
        name="Cybersecurity",
        description="Application security, ethical hacking, cryptography, and secure systems.",
        display_order=9,
    ),
    CategorySeed(
        slug="communication",
        name="Communication",
        description="Public speaking, technical writing, documentation, and presentation craft.",
        display_order=10,
    ),
    CategorySeed(
        slug="aptitude",
        name="Aptitude",
        description=(
            "Quantitative aptitude, logical reasoning, and campus placement problem solving."
        ),
        display_order=11,
    ),
    CategorySeed(
        slug="business-entrepreneurship",
        name="Business and Entrepreneurship",
        description="Product management, financial modeling, startup pitching, and strategy.",
        display_order=12,
    ),
    CategorySeed(
        slug="digital-marketing",
        name="Digital Marketing",
        description="SEO, growth analytics, content strategy, and digital campaign execution.",
        display_order=13,
    ),
    CategorySeed(
        slug="core-engineering",
        name="Core Engineering",
        description="CAD, embedded systems, IoT hardware, and core multidisciplinary engineering.",
        display_order=14,
    ),
)

SKILL_CATEGORY_MAP: dict[str, str] = {
    "cpp": "programming",
    "dsa": "programming",
    "git": "programming",
    "java": "programming",
    "python": "programming",
    "system-design": "programming",
    "deep-learning": "ai-ml",
    "generative-ai": "ai-ml",
    "machine-learning": "ai-ml",
    "data-analytics": "data-science",
    "fastapi": "web-development",
    "nodejs": "web-development",
    "react": "web-development",
    "typescript": "web-development",
    "flutter": "mobile-development",
    "figma": "ui-ux-design",
    "product-design": "ui-ux-design",
    "ui-ux-design": "ui-ux-design",
    "postgresql": "database-management",
    "docker": "cloud-devops",
    "cybersecurity": "cybersecurity",
    "public-speaking": "communication",
    "technical-writing": "communication",
    "financial-modeling": "business-entrepreneurship",
    "product-management": "business-entrepreneurship",
    "startup-pitching": "business-entrepreneurship",
    "cad-modeling": "core-engineering",
    "embedded-systems": "core-engineering",
}

NEW_SKILLS: tuple[SkillSeed, ...] = (
    SkillSeed(
        slug="quantitative-aptitude",
        name="Quantitative Aptitude",
        category_slug="aptitude",
        description="Numerical problem solving for campus placements and competitive exams.",
    ),
    SkillSeed(
        slug="logical-reasoning",
        name="Logical Reasoning",
        category_slug="aptitude",
        description="Analytical puzzles, deductions, and structured reasoning drills.",
    ),
    SkillSeed(
        slug="seo-growth-analytics",
        name="SEO & Growth Analytics",
        category_slug="digital-marketing",
        description="Search optimization, funnel telemetry, and organic acquisition metrics.",
    ),
    SkillSeed(
        slug="content-social-marketing",
        name="Content & Social Marketing",
        category_slug="digital-marketing",
        description="Digital storytelling, distribution strategy, and campaign execution.",
    ),
    SkillSeed(
        slug="kubernetes",
        name="Kubernetes",
        category_slug="cloud-devops",
        description="Container orchestration, deployments, services, and cluster operations.",
    ),
    SkillSeed(
        slug="aws-cloud-foundations",
        name="AWS Cloud Foundations",
        category_slug="cloud-devops",
        description="Core AWS compute, storage, IAM security, and networking architectures.",
    ),
)


async def seed_phase4_catalog() -> tuple[int, int]:
    """Upsert Phase 4 categories, backfill existing skills, and insert new skills."""
    factory = get_session_factory()
    async with factory() as session:
        categories_by_slug: dict[str, SkillCategory] = {}
        for seed in CATEGORIES:
            existing = (
                await session.execute(
                    select(SkillCategory).where(SkillCategory.slug == seed.slug)
                )
            ).scalar_one_or_none()
            if existing is None:
                cat = SkillCategory(
                    slug=seed.slug,
                    name=seed.name,
                    description=seed.description,
                    display_order=seed.display_order,
                    is_active=True,
                )
                session.add(cat)
                await session.flush()
                categories_by_slug[seed.slug] = cat
            else:
                existing.name = seed.name
                existing.description = seed.description
                existing.display_order = seed.display_order
                existing.is_active = True
                categories_by_slug[seed.slug] = existing

        all_skills = (await session.execute(select(Skill))).scalars().all()
        for skill in all_skills:
            mapped_slug = SKILL_CATEGORY_MAP.get(skill.slug)
            if mapped_slug and mapped_slug in categories_by_slug:
                target_cat = categories_by_slug[mapped_slug]
                skill.category = target_cat.slug
                skill.category_id = target_cat.id
            elif skill.category_id is None and skill.category in categories_by_slug:
                skill.category_id = categories_by_slug[skill.category].id

        existing_slugs = {skill.slug for skill in all_skills}
        for seed_skill in NEW_SKILLS:
            target_cat = categories_by_slug[seed_skill.category_slug]
            if seed_skill.slug not in existing_slugs:
                session.add(
                    Skill(
                        slug=seed_skill.slug,
                        name=seed_skill.name,
                        category=target_cat.slug,
                        category_id=target_cat.id,
                        description=seed_skill.description,
                        is_active=True,
                    )
                )

        await session.commit()

        cat_count = (
            await session.execute(select(func.count(SkillCategory.id)))
        ).scalar_one()
        skill_count = (
            await session.execute(select(func.count(Skill.id)))
        ).scalar_one()
        return int(cat_count), int(skill_count)


if __name__ == "__main__":
    cats, skills = asyncio.run(seed_phase4_catalog())
    print(f"Phase 4 catalogue ready: {cats} categories, {skills} skills.")

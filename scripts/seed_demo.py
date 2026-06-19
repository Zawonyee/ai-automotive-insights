"""Seed a demo account, project, and automotive knowledge document."""

from __future__ import annotations

import os
import sys
from pathlib import Path

from sqlalchemy import select

from api.database import SessionLocal, create_app_tables
from api.ingestion import ingest_stored_file
from api.models import Project, User
from api.security import hash_password

DEMO_EMAIL = os.getenv("DEMO_EMAIL", "demo@example.com").lower()
DEMO_PASSWORD = os.getenv("DEMO_PASSWORD", "DemoPass123!")
DEMO_PROJECT_NAME = os.getenv("DEMO_PROJECT_NAME", "新能源 SUV 竞品分析 Demo")
DEMO_SOURCE_PATH = Path("data/demo/automotive_competitor_demo.txt")
DEMO_SOURCE_TEXT = """新能源 SUV 竞品分析 Demo 资料

智能驾驶是新能源 SUV 竞品分析中的核心维度。用户会比较城市 NOA、高速 NOA、自动泊车、接管率和安全冗余。

补能效率决定长途体验。800V 高压平台、快充时间、真实续航和低温能耗，是小鹏 G6、Model Y、理想 L6 等车型的重要对比点。

座舱体验影响家庭用户决策。语音交互、车机流畅度、后排娱乐、空间舒适和跨设备生态，会直接影响用户对产品高级感的判断。

营销建议应该围绕可感知差异化：把智能驾驶、补能效率、座舱体验转化成通勤、跨城、家庭出行三个具体场景，并用证据引用支撑每个卖点。

用户痛点包括价格敏感、续航焦虑、智驾信任不足、售后服务不确定。竞品报告需要同时给出优势、短板、风险和下一步行动。
"""


def main() -> int:
    """Seed deterministic demo data for local and Docker demos."""
    create_app_tables()
    DEMO_SOURCE_PATH.parent.mkdir(parents=True, exist_ok=True)
    DEMO_SOURCE_PATH.write_text(DEMO_SOURCE_TEXT, encoding="utf-8")

    with SessionLocal() as db:
        user = db.scalar(select(User).where(User.email == DEMO_EMAIL))
        if user is None:
            user = User(
                email=DEMO_EMAIL,
                password_hash=hash_password(DEMO_PASSWORD),
                display_name="Demo User",
                status="active",
            )
            db.add(user)
            db.commit()
            db.refresh(user)
        else:
            user.password_hash = hash_password(DEMO_PASSWORD)
            user.display_name = user.display_name or "Demo User"
            user.status = "active"
            db.commit()

        project = db.scalar(
            select(Project).where(
                Project.owner_id == user.id,
                Project.name == DEMO_PROJECT_NAME,
            )
        )
        if project is None:
            project = Project(
                owner_id=user.id,
                name=DEMO_PROJECT_NAME,
                description="内置演示项目：上传资料、RAG 检索、评测和竞品分析闭环。",
            )
            db.add(project)
            db.commit()
            db.refresh(project)

        summary = ingest_stored_file(
            filename=DEMO_SOURCE_PATH.name,
            content_type="text/plain",
            stored_path=DEMO_SOURCE_PATH,
            project_id=project.id,
            db=db,
        )

    sys.stdout.write(
        "\n".join(
            [
                "Demo data seeded.",
                f"- email: {DEMO_EMAIL}",
                f"- password: {DEMO_PASSWORD}",
                f"- project: {DEMO_PROJECT_NAME}",
                f"- document: {summary.filename} ({summary.status}, {summary.chunks_count} chunks)",
            ]
        )
        + "\n"
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

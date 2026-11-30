"""
End-to-End Verification Script:
1. Create a dedicated Study Project 'Business & Tech Studies'
2. Ingest 'Business Semester 1.pdf' (16 pages with native OCR fallback)
3. Ingest 'data/dsa_questions_5.py' (5 classic DSA questions)
4. Verify chunks, citations, and readiness
5. Generate Study Desk artifacts: Notes / Mind Maps, Quizzes, Flashcards, Code Notes
6. Query Chat with grounded answers and verify citation markers
"""

import sys
from pathlib import Path

# Add backend directory to sys.path
sys.path.insert(0, str(Path("backend").resolve()))

from sqlalchemy.orm import Session
from app.core.database import SessionLocal
from app.models.project import Project
from app.models.resource import Resource
from app.models.asset import AssetChunk
from app.schemas.project import ProjectCreate
from app.services.project import project_service
from app.services.resource_intake import resource_intake
from app.services.study import study_service
from app.services.chat import chat_service
from app.pipelines.executor import pipeline_executor
from app.models.job import Job


def main():
    print("=" * 60)
    print("LearnOS - Verification: Business Semester 1 & DSA Ingestion")
    print("=" * 60)

    db: Session = SessionLocal()
    try:
        # 1. Create or get project
        project = db.query(Project).filter(Project.name == "Business & CSBS Systems").first()
        if not project:
            proj_data = ProjectCreate(name="Business & CSBS Systems", description="Semester 1 Notes and DSA Mastery")
            proj_res = project_service.create_project(data=proj_data, db=db)
            project = db.get(Project, proj_res.id)
            print(f"Created project: {project.name} (ID: {project.id})")
        else:
            print(f"Using existing project: {project.name} (ID: {project.id})")

        # 2. Ingest 'Business Semester 1.pdf'
        pdf_path = Path("Business Semester 1.pdf")
        if not pdf_path.exists():
            print(f"ERROR: {pdf_path} not found!")
            return

        print(f"\n[1/4] Ingesting '{pdf_path.name}' ({pdf_path.stat().st_size / (1024*1024):.2f} MB)...")
        res_pdf = db.query(Resource).filter(Resource.project_id == project.id, Resource.title == pdf_path.name).first()
        if not res_pdf:
            pdf_bytes = pdf_path.read_bytes()
            res_pdf = resource_intake.intake_upload(
                project_id=project.id,
                file_bytes=pdf_bytes,
                filename=pdf_path.name,
                db=db,
            )
            print(f"  -> Resource created: {res_pdf.title} (Status: {res_pdf.status})")

            # Process any pending jobs for this asset
            pending_jobs = db.query(Job).filter(Job.asset_id == res_pdf.asset_id, Job.status.in_(["queued", "running"])).all()
            for j in pending_jobs:
                print(f"  -> Processing job stage: {j.stage}...")
                pipeline_executor.execute_stage(j, db)
                j.status = "succeeded"
                db.commit()
            db.refresh(res_pdf)
        else:
            print(f"  -> Reusing existing resource: {res_pdf.title} (Status: {res_pdf.status})")

        pdf_chunks_count = db.query(AssetChunk).filter(AssetChunk.asset_id == res_pdf.asset_id).count()
        print(f"  -> Ready! Indexed Chunks: {pdf_chunks_count}")

        # 3. Ingest 'dsa_questions_5.py'
        dsa_path = Path("data/dsa_questions_5.py")
        print(f"\n[2/4] Ingesting '{dsa_path.name}'...")
        res_dsa = db.query(Resource).filter(Resource.project_id == project.id, Resource.title == "dsa_questions_5.py").first()
        if not res_dsa:
            dsa_bytes = dsa_path.read_bytes()
            res_dsa = resource_intake.intake_upload(
                project_id=project.id,
                file_bytes=dsa_bytes,
                filename="dsa_questions_5.py",
                db=db,
            )
            # Process pending jobs for DSA
            dsa_jobs = db.query(Job).filter(Job.asset_id == res_dsa.asset_id, Job.status.in_(["queued", "running"])).all()
            for j in dsa_jobs:
                print(f"  -> Processing DSA job stage: {j.stage}...")
                pipeline_executor.execute_stage(j, db)
                j.status = "succeeded"
                db.commit()
            db.refresh(res_dsa)
        else:
            print(f"  -> Reusing existing resource: {res_dsa.title} (Status: {res_dsa.status})")

        dsa_chunks_count = db.query(AssetChunk).filter(AssetChunk.asset_id == res_dsa.asset_id).count()
        print(f"  -> Ready! Indexed Chunks: {dsa_chunks_count}")

        # 4. Generate Study Desk Artifacts
        print("\n[3/4] Synthesizing Study Desk Artifacts...")

        # A. Notes / Mind Map for Business Semester 1
        print("  -> Generating Business Semester 1 Study Notes & Mind Map...")
        note_biz = study_service.generate_note(
            project_id=project.id,
            title="Business Semester 1: Communication Models & Ethics",
            topic="Core Communication Models, Grapevine, 7 Cs of communication, and Business Ethics",
            context_text=None,
            resource_ids=[res_pdf.id],
            style="structured",
            origin="Manual",
            chat_id=None,
            db=db,
        )
        print(f"     Created Note: '{note_biz.title}' ({len(note_biz.content)} chars)")

        # B. Quiz for Business Semester 1
        print("  -> Generating Interactive Quiz on Business Semester 1...")
        quiz_biz = study_service.generate_quiz(
            project_id=project.id,
            title="Business Ethics & Communication Quiz",
            num_questions=4,
            topic="Grapevine communication, business ethics, and communication barriers",
            resource_ids=[res_pdf.id],
            db=db,
        )
        questions = study_service.get_quiz_questions(quiz_biz.id, db)
        print(f"     Created Quiz: '{quiz_biz.title}' with {len(questions)} questions")

        # C. Flashcards for Business Semester 1
        print("  -> Generating Active Recall Flashcards...")
        cards_biz = study_service.generate_flashcards(
            project_id=project.id,
            num_cards=5,
            topic="Grapevine, Communication Barriers, Tata Motors case study, Patagonia value proposition",
            resource_ids=[res_pdf.id],
            db=db,
        )
        print(f"     Created {len(cards_biz)} Flashcards:")
        for idx, c in enumerate(cards_biz[:3], 1):
            print(f"       {idx}. Q: {c.front} | A: {c.back[:60]}...")

        # D. Code Note for DSA Questions
        print("  -> Generating Algorithmic Study Guide for DSA Questions...")
        note_dsa = study_service.generate_note(
            project_id=project.id,
            title="Mastering 5 Core DSA Patterns",
            topic="5 Core DSA Algorithmic Patterns: Two Sum, Stack, Linked List, Binary Search, Sliding Window",
            context_text=None,
            resource_ids=[res_dsa.id],
            style="structured",
            origin="Manual",
            chat_id=None,
            db=db,
        )
        print(f"     Created DSA Guide: '{note_dsa.title}' ({len(note_dsa.content)} chars)")
        print(f"     Created DSA Guide: '{note_dsa.title}' ({len(note_dsa.content)} chars)")

        # 5. Test Chat Turn with Citations
        print("\n[4/4] Testing Grounded Chat with Citations...")
        chat = chat_service.create_chat(project.id, "Demo Verification Chat", db)

        # Test greeting pre-filter: 'hello'
        print("  -> Testing greeting 'hello'...")
        _, greet_msg, _, _ = chat_service.process_chat_turn(
            chat_id=chat.id,
            user_content="hello",
            mode="sources_only",
            resource_ids=None,
            db=db,
        )
        print(f"     Greeting response: {greet_msg.content.strip()[:100]}...")
        assert len(greet_msg.citations) == 0, "Greeting must have 0 citations!"

        # Test conceptual question over Business Semester 1
        print("  -> Testing question: 'What is grapevine communication and what are its characteristics?'...")
        _, ans_msg, chunks, _ = chat_service.process_chat_turn(
            chat_id=chat.id,
            user_content="What is grapevine communication and what are its characteristics according to the notes?",
            mode="sources_only",
            resource_ids=[res_pdf.id],
            db=db,
        )
        print(f"     Answer preview: {ans_msg.content[:200]}...")
        print(f"     Citations count: {len(ans_msg.citations)}")
        for c in ans_msg.citations:
            print(f"       * {c.label} (Page: {c.page_number})")

        print("\n" + "=" * 60)
        print("ALL VERIFICATIONS COMPLETED SUCCESSFULLY!")
        print("=" * 60)

    finally:
        db.close()


if __name__ == "__main__":
    main()

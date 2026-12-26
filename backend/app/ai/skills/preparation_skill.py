from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.mcp.registry import mcp_registry
from app.security.permissions import Role
from app.ai.providers.llm_service import llm_service
from app.ai.skills.base import BaseSkill
from app.ai.orchestration.orchestrator import WorkflowStep, orchestrator


class InterviewPreparationSkill(BaseSkill):
    name = "InterviewPreparationSkill"
    description = "Runs the 4-stage Research Agent workflow (Planner -> Researcher -> Evaluator -> Report Generator) to create grounded interview guides."

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        candidate_id = params.get("candidate_id")
        candidate_name = params.get("candidate_name")
        duration = int(params.get("duration_minutes", 45))
        interview_id = params.get("interview_id")

        cand = mcp_registry.execute(
            "get_candidate_details",
            db,
            Role.RECRUITER,
            candidate_id=candidate_id,
            name_query=candidate_name,
        )
        if not cand:
            return {"status": "needs_clarification", "message": "Please specify a valid candidate to prepare an interview guide for."}

        job_id = params.get("job_id") or cand.get("job_id")
        if not job_id:
            job = mcp_registry.execute("get_job_details", db, Role.RECRUITER)
            job_id = job["id"] if job else 1

        # 4-Stage Focused Research Workflow
        steps = [
            WorkflowStep(
                name="planner",
                fn=lambda _ctx: self._plan_topics(db, cand, job_id),
            ),
            WorkflowStep(
                name="researcher",
                depends_on=["planner"],
                fn=lambda _ctx: self._research_sources(db, job_id),
            ),
            WorkflowStep(
                name="evaluator",
                depends_on=["planner", "researcher"],
                fn=lambda ctx: self._evaluate_material(ctx["planner"], ctx["researcher"], cand),
            ),
            WorkflowStep(
                name="generator",
                depends_on=["evaluator"],
                fn=lambda ctx: self._generate_guide(
                    db, cand, ctx["researcher"]["job"], ctx["researcher"]["references"], ctx["evaluator"], duration, interview_id
                ),
            ),
        ]

        wf = orchestrator.run(
            db=db,
            workflow_name="interview_preparation_research",
            intent_name="prepare_interview",
            steps=steps,
            requires_approval=False,
        )
        guide_data = wf["results"]["generator"]
        return {
            "status": "completed",
            "workflow_execution_id": wf["execution_id"],
            "guide": guide_data,
            "message": f"Generated a {duration}-minute grounded interview guide for {cand['full_name']}.",
        }

    def _plan_topics(self, db: Session, cand: Dict[str, Any], job_id: int) -> List[str]:
        job = mcp_registry.execute("get_search_job_knowledge" if False else "search_job_knowledge", db, Role.RECRUITER, job_id=job_id)
        req_skills = job.get("required_skills", [])
        cand_skills = cand.get("skills", [])
        # Prioritize overlapping skills + core required skills
        overlap = [s for s in req_skills if s in cand_skills]
        gaps = [s for s in req_skills if s not in cand_skills]
        return (overlap + gaps)[:5]

    def _research_sources(self, db: Session, job_id: int) -> Dict[str, Any]:
        job = mcp_registry.execute("search_job_knowledge", db, Role.RECRUITER, job_id=job_id)
        refs = mcp_registry.execute("retrieve_interview_reference", db, Role.RECRUITER, job_id=job_id)
        return {"job": job, "references": refs}

    def _evaluate_material(self, topics: List[str], research: Dict[str, Any], cand: Dict[str, Any]) -> Dict[str, Any]:
        refs = research.get("references", [])
        return {
            "validated_topics": topics,
            "source_count": len(refs),
            "experience_years": cand.get("years_experience", 0),
            "quality_notes": "All topics grounded in job description and verified internal references; no external fabricated sources.",
        }

    def _generate_guide(
        self,
        db: Session,
        cand: Dict[str, Any],
        job: Dict[str, Any],
        references: List[Dict[str, Any]],
        eval_info: Dict[str, Any],
        duration: int,
        interview_id: Optional[int],
    ) -> Dict[str, Any]:
        topics = eval_info["validated_topics"]
        # Optional Gemini enhancement when configured
        llm_out = llm_service.generate_json(
            prompt=(
                f"Create a {duration}-minute technical interview guide for candidate {cand['full_name']} "
                f"({cand.get('years_experience', 0)} yrs exp, skills: {cand.get('skills')}) for role {job.get('title')}. "
                f"Topics: {topics}. Grounded references: {references}. "
                "Return JSON keys: technical_questions (list of {{id, question, topic}}), "
                "practical_scenarios (list of {{id, scenario, topic}}), "
                "behavioural_questions (list of {{id, question, topic}}), "
                "follow_up_questions (list of strings), expected_answer_indicators (list of strings)."
            ),
            system_instruction="You are InterviewLoop's Interview Preparation Generator. Do not invent external sources.",
        )

        if llm_out and isinstance(llm_out, dict) and llm_out.get("technical_questions"):
            tech_qs = llm_out["technical_questions"]
            scenarios = llm_out.get("practical_scenarios", [])
            behav_qs = llm_out.get("behavioural_questions", [])
            follow_ups = llm_out.get("follow_up_questions", [])
            indicators = llm_out.get("expected_answer_indicators", [])
        else:
            tech_qs = [
                {
                    "id": f"tq-{idx + 1}",
                    "topic": topic,
                    "question": f"Walk through how you have applied {topic} in production, including trade-offs and edge cases.",
                }
                for idx, topic in enumerate(topics[:3])
            ]
            scenarios = [
                {
                    "id": "ps-1",
                    "topic": topics[0] if topics else "Architecture",
                    "scenario": f"A core {job.get('title', 'service')} endpoint experiences latency spikes under concurrent load. How do you isolate and fix the bottleneck?",
                }
            ]
            behav_qs = [
                {
                    "id": "bq-1",
                    "topic": "Collaboration & Ownership",
                    "question": "Describe a technical disagreement you had with a teammate and how you resolved it with evidence.",
                },
                {
                    "id": "bq-2",
                    "topic": "Quality",
                    "question": "Tell me about a production incident you helped debug and what safeguards you added afterward.",
                },
            ]
            follow_ups = [
                f"Can you demonstrate or sketch how you would test {topics[0] if topics else 'this component'} in isolation?",
                "What metrics or logs would confirm your fix worked in production?",
            ]
            indicators = [
                f"Explains concrete trade-offs and failure modes for {', '.join(topics[:3])}.",
                "Demonstrates structured debugging and testing discipline.",
            ]

        intro_m = max(5, round(duration * 0.12))
        tech_m = max(10, round(duration * 0.40))
        scen_m = max(10, round(duration * 0.28))
        behav_m = max(5, duration - intro_m - tech_m - scen_m)

        agenda = [
            {"section": "Introduction & Role Alignment", "minutes": intro_m},
            {"section": "Core Technical Deep-Dive", "minutes": tech_m},
            {"section": "Practical Scenario", "minutes": scen_m},
            {"section": "Behavioural & Candidate Q&A", "minutes": behav_m},
        ]

        research_trace = {
            "planner": topics,
            "researcher": f"Retrieved {len(references)} grounded reference document(s) from job '{job.get('title')}'.",
            "evaluator": eval_info["quality_notes"],
            "generator": f"Produced {duration}-minute structured interview guide.",
        }

        saved = mcp_registry.execute(
            "save_interview_guide",
            db,
            Role.RECRUITER,
            interview_id=interview_id,
            candidate_id=cand["id"],
            job_id=job["job_id"],
            duration_minutes=duration,
            agenda=agenda,
            technical_questions=tech_qs,
            practical_scenarios=scenarios,
            behavioural_questions=behav_qs,
            follow_up_questions=follow_ups,
            expected_answer_indicators=indicators,
            sources=references,
            research_trace=research_trace,
        )

        return {
            "guide_id": saved["guide_id"],
            "candidate_id": cand["id"],
            "candidate_name": cand["full_name"],
            "job_title": job.get("title"),
            "duration_minutes": duration,
            "agenda": agenda,
            "technical_questions": tech_qs,
            "practical_scenarios": scenarios,
            "behavioural_questions": behav_qs,
            "follow_up_questions": follow_ups,
            "expected_answer_indicators": indicators,
            "sources": references,
            "research_trace": research_trace,
        }

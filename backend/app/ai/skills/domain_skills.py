from typing import Any, Dict, List, Optional
from sqlalchemy.orm import Session

from app.mcp.server import read_only_mcp
from app.security.permissions import Role
from app.ai.skills.base import BaseSkill, SkillInput, SkillOutput


class CandidateSearchSkill(BaseSkill):
    name = "CandidateSearchSkill"
    description = "Searches candidates and performs deterministic skill-gap matching against job requirements."
    supported_intents = {"find_candidates", "list_candidates", "candidate_details", "candidate_management"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        intent = params.get("intent", "find_candidates")
        tool_calls: List[Dict[str, Any]] = []

        if intent == "candidate_details" or entities.get("requested_action") == "details":
            res = read_only_mcp.invoke(
                "get_candidate_details",
                {"candidate_id": entities.get("candidate_id"), "name_query": entities.get("candidate_name")},
                db=db,
            )
            tool_calls.append({"tool": "get_candidate_details", "found": res.get("found", False)})
            c = res.get("item")
            if not c:
                return {"status": "completed", "message": "No matching candidate was found in the database.", "data": {}, "tool_calls": tool_calls, "result_items": []}
            return {
                "status": "completed",
                "message": (
                    f"{c['full_name']} ({c['email']}) — {c['interview_status']}\n"
                    f"Position: {c.get('job_title') or 'Unassigned'} · Experience: {c['years_experience']} yrs\n"
                    f"Skills: {', '.join(c.get('skills') or [])}"
                ),
                "data": {"item": c, "kind": "candidate_details"},
                "tool_calls": tool_calls,
                "result_items": [{"type": "candidate", "id": c["id"], "label": c["full_name"]}],
            }

        job_id = entities.get("job_id")
        job_item = None
        if job_id:
            j_res = read_only_mcp.invoke("get_job_details", {"job_id": job_id}, db=db)
            tool_calls.append({"tool": "get_job_details", "job_id": job_id})
            job_item = j_res.get("item")

        c_res = read_only_mcp.invoke("list_candidates", {"job_id": job_id}, db=db)
        tool_calls.append({"tool": "list_candidates", "job_id": job_id, "count": c_res["count"]})
        candidates = c_res["items"]

        # Deterministic skill matching if job_item is present
        req_skills = [s.lower() for s in (job_item.get("required_skills") or [])] if job_item else []
        enriched = []
        for c in candidates:
            c_skills_lower = {s.lower(): s for s in (c.get("skills") or [])}
            matched = [s for s in (job_item.get("required_skills") or []) if s.lower() in c_skills_lower] if job_item else []
            missing = [s for s in (job_item.get("required_skills") or []) if s.lower() not in c_skills_lower] if job_item else []
            enriched.append({
                **c,
                "matched_skills": matched,
                "missing_skills": missing,
                "match_ratio": f"{len(matched)}/{len(req_skills)}" if req_skills else "N/A",
            })

        if not enriched:
            scope = f" for {job_item['title']}" if job_item else ""
            return {
                "status": "completed",
                "message": f"No matching candidates were found{scope}.",
                "data": {"items": [], "job": job_item, "kind": "candidate_discovery"},
                "tool_calls": tool_calls,
                "result_items": [],
            }

        enriched.sort(key=lambda x: len(x["matched_skills"]), reverse=True)
        lines = []
        for i, c in enumerate(enriched):
            gap_note = f" | Missing: {', '.join(c['missing_skills'])}" if c["missing_skills"] else " | All required skills matched"
            matched_note = f"Matched {c['match_ratio']} ({', '.join(c['matched_skills'])})" if req_skills else f"Skills: {', '.join(c['skills'])}"
            lines.append(f"{i + 1}. {c['full_name']} ({c['years_experience']}y, {c['interview_status']}) — {matched_note}{gap_note if req_skills else ''}")

        header = f"Candidate Discovery for {job_item['title']}:" if job_item else "Candidates in database:"
        return {
            "status": "completed",
            "message": header + "\n" + "\n".join(lines),
            "data": {"items": enriched, "job": job_item, "kind": "candidate_discovery"},
            "tool_calls": tool_calls,
            "result_items": [{"type": "candidate", "id": c["id"], "label": c["full_name"]} for c in enriched],
        }


class JobManagementSkill(BaseSkill):
    name = "JobManagementSkill"
    description = "Lists open job positions and retrieves detailed job requirements."
    supported_intents = {"list_jobs", "job_management"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        tool_calls: List[Dict[str, Any]] = []

        if entities.get("requested_action") == "details" and entities.get("job_id"):
            res = read_only_mcp.invoke("get_job_details", {"job_id": entities["job_id"]}, db=db)
            tool_calls.append({"tool": "get_job_details", "job_id": entities["job_id"]})
            j = res.get("item")
            if not j:
                return {"status": "completed", "message": "Job position not found.", "data": {}, "tool_calls": tool_calls, "result_items": []}
            return {
                "status": "completed",
                "message": f"{j['title']} ({j['department']} · {j['location']})\nRequired skills: {', '.join(j['required_skills'])}\n{j['description']}",
                "data": {"item": j, "kind": "job_details"},
                "tool_calls": tool_calls,
                "result_items": [{"type": "job", "id": j["id"], "label": j["title"]}],
            }

        res = read_only_mcp.invoke("list_jobs", {"status": "open"}, db=db)
        tool_calls.append({"tool": "list_jobs", "count": res["count"]})
        items = res["items"]
        if not items:
            return {"status": "completed", "message": "No open job positions found in the database.", "data": {"items": []}, "tool_calls": tool_calls, "result_items": []}
        lines = [f"{i + 1}. {j['title']} ({j['department']} · {j['location']})" for i, j in enumerate(items)]
        return {
            "status": "completed",
            "message": "Open job positions:\n" + "\n".join(lines),
            "data": {"items": items, "kind": "jobs"},
            "tool_calls": tool_calls,
            "result_items": [{"type": "job", "id": j["id"], "label": j["title"]} for j in items],
        }


class InterviewerAvailabilitySkill(BaseSkill):
    name = "InterviewerAvailabilitySkill"
    description = "Queries interviewers, specializations, and real availability windows."
    supported_intents = {"list_interviewers", "interviewer_availability", "interviewer_management", "availability_management"}
    input_schema = SkillInput
    output_schema = SkillOutput
    required_permissions = {Role.RECRUITER, Role.INTERVIEWER, Role.SYSTEM}

    def execute(self, db: Session, params: Dict[str, Any], context: Optional[Dict[str, Any]] = None) -> Dict[str, Any]:
        entities = params.get("entities") or {}
        intent = params.get("intent", "interviewer_availability")
        tool_calls: List[Dict[str, Any]] = []

        if intent in {"list_interviewers", "interviewer_management"}:
            res = read_only_mcp.invoke("list_interviewers", {"job_id": entities.get("job_id")}, db=db)
            tool_calls.append({"tool": "list_interviewers", "count": res["count"]})
            items = res["items"]
            if not items:
                return {"status": "completed", "message": "No active interviewers found.", "data": {"items": []}, "tool_calls": tool_calls, "result_items": []}
            lines = [f"{i + 1}. {iv['full_name']} ({iv['role_title']}) — {', '.join(iv['specialisations'])}" for i, iv in enumerate(items)]
            return {
                "status": "completed",
                "message": "Interviewers:\n" + "\n".join(lines),
                "data": {"items": items, "kind": "interviewers"},
                "tool_calls": tool_calls,
                "result_items": [{"type": "interviewer", "id": iv["id"], "label": iv["full_name"]} for iv in items],
            }

        res = read_only_mcp.invoke(
            "get_interviewer_availability",
            {
                "interviewer_id": entities.get("interviewer_id"),
                "job_id": entities.get("job_id"),
                "date_reference": entities.get("date_reference"),
            },
            db=db,
        )
        tool_calls.append({"tool": "get_interviewer_availability", "count": res["count"]})
        items = res["items"]
        if not items:
            return {"status": "completed", "message": "No matching interviewer availability windows were found.", "data": {"items": []}, "tool_calls": tool_calls, "result_items": []}
        lines = [f"- {sl['interviewer_name']}: {sl['start_time']} to {sl['end_time']}" for sl in items[:10]]
        return {
            "status": "completed",
            "message": "Available interviewer windows (UTC):\n" + "\n".join(lines),
            "data": {"items": items, "kind": "availability"},
            "tool_calls": tool_calls,
            "result_items": [],
        }

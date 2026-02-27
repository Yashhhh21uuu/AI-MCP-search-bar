"""
AI-based task prioritization module.
Uses OpenAI to intelligently score and rank tasks based on multiple factors.
"""
import json
import re
from typing import List, Dict, Any, Optional
from openai import OpenAI
from .config import OPENAI_API_KEY


class AIPrioritizer:
    """AI-powered task prioritization system."""
    
    def __init__(self):
        self.client = OpenAI(api_key=OPENAI_API_KEY) if OPENAI_API_KEY else None
    
    def prioritize_tasks(
        self,
        tasks: List[Dict[str, Any]],
        user_context: Optional[str] = None,
        query: Optional[str] = None
    ) -> List[Dict[str, Any]]:
        """
        Prioritize tasks using AI based on urgency, importance, due dates, and context.
        
        Args:
            tasks: List of task dictionaries
            user_context: Optional context about the user's current situation
            query: Optional search query for context
            
        Returns:
            List of tasks sorted by AI-calculated priority score (highest first)
        """
        if not self.client or not tasks:
            return tasks
        
        try:
            # Score tasks using AI
            scored_tasks = self._score_tasks_with_ai(tasks, user_context, query)
            
            # Sort by priority score (descending)
            scored_tasks.sort(key=lambda x: x.get('ai_priority_score', 0), reverse=True)
            
            return scored_tasks
        except Exception as e:
            print(f"Error in AI prioritization: {e}")
            return tasks
    
    def _score_tasks_with_ai(
        self,
        tasks: List[Dict[str, Any]],
        user_context: Optional[str],
        query: Optional[str]
    ) -> List[Dict[str, Any]]:
        """Use OpenAI to score each task's priority."""
        
        # Prepare task summaries for AI analysis
        task_summaries = []
        for i, task in enumerate(tasks):
            summary = {
                "index": i,
                "title": task.get("title", task.get("name", "")),
                "description": task.get("description", task.get("body", "")),
                "due_date": task.get("due_date", task.get("due", None)),
                "priority": task.get("priority", task.get("priority_label", None)),
                "status": task.get("status", task.get("state", None)),
                "created_at": task.get("created_at", None),
                "updated_at": task.get("updated_at", None),
            }
            task_summaries.append(summary)
        
        # Build prompt for AI
        context_info = f"\nUser context: {user_context}" if user_context else ""
        query_info = f"\nSearch query: {query}" if query else ""
        
        prompt = f"""You are a task prioritization expert. Analyze the following tasks and assign a priority score from 0-100 to each task based on:

1. Urgency (due dates, deadlines)
2. Importance (task impact, dependencies)
3. Recency (how recently updated/created)
4. Status (in-progress tasks may be higher priority)
5. User context and search query relevance

Consider:
- Tasks due soon or overdue should score higher
- Tasks marked as high/urgent priority should score higher
- Tasks that match the user's query context should score higher
- Active/in-progress tasks may need immediate attention

Return ONLY a JSON array of scores, one per task, in the same order. Format: [score1, score2, ...]

Tasks to prioritize:
{json.dumps(task_summaries, indent=2, default=str)}
{context_info}{query_info}

JSON array of scores:"""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",  # Using cost-effective model
                messages=[
                    {"role": "system", "content": "You are a task prioritization expert. Return only valid JSON arrays."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.3,  # Lower temperature for more consistent scoring
                max_tokens=500
            )
            
            scores_text = response.choices[0].message.content.strip()
            # Remove markdown code blocks if present
            if scores_text.startswith("```"):
                scores_text = scores_text.split("```")[1]
                if scores_text.startswith("json"):
                    scores_text = scores_text[4:]
                scores_text = scores_text.strip()
            
            scores = json.loads(scores_text)
            
            # Add scores to tasks
            for i, task in enumerate(tasks):
                if i < len(scores):
                    task['ai_priority_score'] = float(scores[i])
                    task['ai_priority_rank'] = i + 1
                else:
                    task['ai_priority_score'] = 50.0  # Default score
                    task['ai_priority_rank'] = len(tasks)
            
            return tasks
            
        except Exception as e:
            print(f"Error scoring tasks with AI: {e}")
            # Fallback: assign default scores
            for i, task in enumerate(tasks):
                task['ai_priority_score'] = 50.0
                task['ai_priority_rank'] = i + 1
            return tasks
    
    def extract_filters_from_query(self, query: str, current_user: str = "me") -> Dict[str, Any]:
        """
        Use AI to extract ALL filters from natural language query.
        Extracts: priority, assigned_by, assigned_to, due dates, pod types, overdue status.
        
        Returns:
            Dict with all extracted filters matching the ParsedFilters schema
        """
        if not self.client:
            return self._fallback_extract_filters(query, current_user)
        
        prompt = f"""Analyze this task search query and extract ALL filter information.

Query: "{query}"
Current user context: "{current_user}"

Extract and return a JSON object with these exact fields:
- priority_labels: array of priority levels mentioned (can be: "low", "medium", "high", "urgent")
- assigned_to: person name if query asks for tasks assigned TO someone (null if not mentioned, or "{current_user}" if "me"/"my tasks")
- assigned_by: person name if query asks for tasks assigned BY someone (null if not mentioned)
- due: due date filter - can be "today", "tomorrow", "week" (for this week), or null
- pod: pod type - can be "public" (for public pod), "self" (for self pod), or null
- only_overdue: boolean - true if query mentions overdue tasks
- urgency_level: overall urgency assessment ("low", "medium", "high", "urgent", "critical", or null)
- time_sensitivity: boolean indicating if query is time-sensitive

IMPORTANT RULES FOR ASSIGNED_BY (tasks created/assigned BY someone):
- "tasks by X" or "tasks by X" -> assigned_by = "X" (CRITICAL: "by" indicates the creator/assigner)
- "tasks from X" -> assigned_by = "X"
- "X's tasks" -> assigned_by = "X"
- "assigned by X" -> assigned_by = "X"
- "tasks created by X" -> assigned_by = "X"
- "tasks given by X" -> assigned_by = "X"
- When you see "tasks by [name]" or "[name]'s tasks", extract the name as assigned_by

IMPORTANT RULES FOR ASSIGNED_TO (tasks assigned TO someone):
- "assigned to me" or "my tasks" -> assigned_to = "{current_user}"
- "assigned to X" -> assigned_to = "X"
- "tasks for X" -> assigned_to = "X"
- "X's assigned tasks" (when X is receiving tasks) -> assigned_to = "X"

OTHER RULES:
1. Extract person names accurately (e.g., "meghana", "yashaswini", "john", "sarah")
2. "public pod" or "public" -> pod = "public"
3. "self pod" or "my pod" -> pod = "self"
4. "today" -> due = "today"
5. "tomorrow" -> due = "tomorrow"
6. "this week" or "week" -> due = "week"
7. "overdue" -> only_overdue = true
8. Extract priority from words like "urgent", "high priority", "low priority", etc.

Examples:
- "tasks by yashaswini" -> {{"priority_labels": [], "assigned_by": "yashaswini", "assigned_to": null, "due": null, "pod": null, "only_overdue": false, "urgency_level": null, "time_sensitivity": false}}
- "give me tasks assigned by meghana" -> {{"priority_labels": [], "assigned_by": "meghana", "assigned_to": null, "due": null, "pod": null, "only_overdue": false, "urgency_level": null, "time_sensitivity": false}}
- "all tasks from public pod" -> {{"priority_labels": [], "assigned_by": null, "assigned_to": null, "due": null, "pod": "public", "only_overdue": false, "urgency_level": null, "time_sensitivity": false}}
- "urgent tasks assigned to me due today" -> {{"priority_labels": ["urgent"], "assigned_to": "{current_user}", "assigned_by": null, "due": "today", "pod": null, "only_overdue": false, "urgency_level": "urgent", "time_sensitivity": true}}
- "high priority tasks from john in public pod" -> {{"priority_labels": ["high"], "assigned_by": "john", "assigned_to": null, "due": null, "pod": "public", "only_overdue": false, "urgency_level": "high", "time_sensitivity": false}}
- "tasks assigned by sarah that are overdue" -> {{"priority_labels": [], "assigned_by": "sarah", "assigned_to": null, "due": null, "pod": null, "only_overdue": true, "urgency_level": null, "time_sensitivity": false}}
- "meghana's tasks" -> {{"priority_labels": [], "assigned_by": "meghana", "assigned_to": null, "due": null, "pod": null, "only_overdue": false, "urgency_level": null, "time_sensitivity": false}}

Return ONLY valid JSON (no markdown, no code blocks):"""
        
        try:
            response = self.client.chat.completions.create(
                model="gpt-4o-mini",
                messages=[
                    {"role": "system", "content": "You are a query analysis expert for a task management system. Extract filter information accurately. Return only valid JSON."},
                    {"role": "user", "content": prompt}
                ],
                temperature=0.1,  # Very low temperature for consistent extraction
                max_tokens=300
            )
            
            result_text = response.choices[0].message.content.strip()
            # Remove markdown code blocks if present
            if result_text.startswith("```"):
                result_text = result_text.split("```")[1]
                if result_text.startswith("json"):
                    result_text = result_text[4:]
                result_text = result_text.strip()
            
            extracted = json.loads(result_text)
            
            # Normalize the response to ensure all fields are present
            filters = {
                "priority_labels": extracted.get("priority_labels", []),
                "assigned_to": extracted.get("assigned_to"),
                "assigned_by": extracted.get("assigned_by"),
                "due": extracted.get("due"),
                "pod": extracted.get("pod"),
                "only_overdue": extracted.get("only_overdue", False),
                "urgency_level": extracted.get("urgency_level"),
                "time_sensitivity": extracted.get("time_sensitivity", False),
            }
            
            # Handle "me" or current_user references
            if filters["assigned_to"] and filters["assigned_to"].lower() in ["me", "my", "myself"]:
                filters["assigned_to"] = current_user
            
            return filters
            
        except Exception as e:
            print(f"Error extracting filters from query with AI: {e}")
            return self._fallback_extract_filters(query, current_user)
    
    def _fallback_extract_filters(self, query: str, current_user: str) -> Dict[str, Any]:
        """Fallback keyword-based filter extraction."""
        q = query.lower()
        filters = {
            "priority_labels": [],
            "assigned_to": None,
            "assigned_by": None,
            "due": None,
            "pod": None,
            "only_overdue": False,
            "urgency_level": None,
            "time_sensitivity": False,
        }
        
        # Priority
        for p in ["low", "medium", "high", "urgent"]:
            if p in q:
                filters["priority_labels"].append(p)
        
        # Assigned to me
        if "assigned to me" in q or "my tasks" in q:
            filters["assigned_to"] = current_user
        
        # Assigned by X - handle multiple patterns
        # Pattern: "tasks by X" or "by X"
        if " by " in q:
            parts = q.split(" by ")
            if len(parts) > 1:
                after_by = parts[-1].strip()
                name = after_by.split()[0] if after_by.split() else None
                if name and name not in ["me", "my", "myself", "public", "self"]:
                    filters["assigned_by"] = name
        
        # Pattern: "assigned by X"
        if "assigned by" in q:
            parts = q.split("assigned by")
            if len(parts) > 1:
                name = parts[-1].strip().split()[0]
                if name and name not in ["me", "my", "myself"]:
                    filters["assigned_by"] = name
        
        # Pattern: "tasks from X" or "from X"
        if "tasks from" in q or ("from" in q and "tasks" in q):
            parts = q.split("from")
            if len(parts) > 1:
                after_from = parts[-1].strip()
                name = after_from.split()[0] if after_from.split() else None
                if name and name not in ["me", "my", "public", "self"]:
                    filters["assigned_by"] = name
        
        # Pattern: "X's tasks" (possessive)
        possessive_match = re.search(r"(\w+)'s tasks", q)
        if possessive_match:
            name = possessive_match.group(1)
            if name and name.lower() not in ["my", "me"]:
                filters["assigned_by"] = name
        
        # Date logic
        if "today" in q:
            filters["due"] = "today"
        elif "tomorrow" in q:
            filters["due"] = "tomorrow"
        elif "this week" in q:
            filters["due"] = "week"
        
        # Overdue
        if "overdue" in q:
            filters["only_overdue"] = True
        
        # Pod
        if "public pod" in q or ("public" in q and "pod" in q):
            filters["pod"] = "public"
        elif "self pod" in q or ("self" in q and "pod" in q):
            filters["pod"] = "self"
        
        return filters
    
    def extract_priority_from_query(self, query: str) -> Dict[str, Any]:
        """
        Use AI to extract priority and intent from natural language query.
        DEPRECATED: Use extract_filters_from_query instead for comprehensive extraction.
        
        Returns:
            Dict with priority_labels, urgency_level, and other extracted filters
        """
        # Use the comprehensive method
        filters = self.extract_filters_from_query(query)
        return {
            "priority_labels": filters.get("priority_labels", []),
            "urgency_level": filters.get("urgency_level"),
            "time_sensitivity": filters.get("time_sensitivity", False),
        }


# Singleton instance
_prioritizer = None

def get_prioritizer() -> AIPrioritizer:
    """Get or create the AI prioritizer instance."""
    global _prioritizer
    if _prioritizer is None:
        _prioritizer = AIPrioritizer()
    return _prioritizer


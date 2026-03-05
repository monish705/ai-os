import os
import json
import logging
from abc import ABC, abstractmethod

logger = logging.getLogger(__name__)

class BaseModel(ABC):
    @abstractmethod
    async def call(self, *args, **kwargs):
        pass

class ModelRouter:
    def __init__(self, config_path: str = None):
        self.planners = {}
        self.critics = {}
        self.config = self._load_config(config_path)
        
    def _load_config(self, path):
        if path and os.path.exists(path):
            with open(path, 'r') as f:
                return json.load(f)
        return {
            "planner": {"primary": "llama-3.3-70b-versatile", "fallback": "llama-3.1-8b-instant"},
            "critic": {"primary": "meta-llama/llama-4-scout-17b-16e-instruct", "fallback": "llama-3.3-70b-versatile"}
        }

    def register_planner(self, name: str, planner: BaseModel):
        self.planners[name] = planner

    def register_critic(self, name: str, critic: BaseModel):
        self.critics[name] = critic

    async def plan(self, task: str, screenshot: str, context: dict, tool_stats: dict):
        primary = self.config["planner"]["primary"]
        fallback = self.config["planner"]["fallback"]
        
        try:
            return await self.planners[primary].call(task, screenshot, context, tool_stats)
        except Exception as e:
            logger.warning(f"Primary planner {primary} failed: {e}. Trying fallback {fallback}.")
            return await self.planners[fallback].call(task, screenshot, context, tool_stats)

    async def verify(self, task: str, expected: str, before: str, after: str):
        primary = self.config["critic"]["primary"]
        fallback = self.config["critic"]["fallback"]
        
        try:
            return await self.critics[primary].call(task, expected, before, after)
        except Exception as e:
            logger.warning(f"Primary critic {primary} failed: {e}. Trying fallback {fallback}.")
            return await self.critics[fallback].call(task, expected, before, after)

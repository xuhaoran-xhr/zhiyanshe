# -*- coding: utf-8 -*-
"""
后端服务单例。

把 modules/ 里现有的 ConfigManager / APIClient / AcademicPolisher 等
业务对象集中在这里实例化，再被 routes 复用。
"""

from __future__ import annotations

import threading
from typing import Optional

from modules.runtime_paths import get_runtime_paths
from modules.config import ConfigManager
from modules.api_client import APIClient
from modules.ai_reducer import AIReducer
from modules.aux_tools import AuxTools
from modules.history import HistoryManager
from modules.intelligent_corrector import IntelligentCorrector
from modules.knowledge_base import KnowledgeBaseStore
from modules.paper_writer import PaperWriter
from modules.plagiarism import PlagiarismReducer
from modules.polisher import AcademicPolisher
from modules.prompt_center import PromptCenter
from modules.report_importer import ReportImportEngine
from modules.skills_runtime import SkillManager
from modules.usage_stats import UsageStatsStore


class _ServiceContainer:
    """所有后端共享的业务对象。线程安全的懒初始化。"""

    def __init__(self) -> None:
        self._lock = threading.Lock()
        self._initialized = False

        self.runtime_paths = None
        self.config_mgr: Optional[ConfigManager] = None
        self.api_client: Optional[APIClient] = None
        self.prompt_center: Optional[PromptCenter] = None
        self.polisher: Optional[AcademicPolisher] = None
        self.paper_writer: Optional[PaperWriter] = None
        self.ai_reducer: Optional[AIReducer] = None
        self.plagiarism: Optional[PlagiarismReducer] = None
        self.corrector: Optional[IntelligentCorrector] = None
        self.history_mgr: Optional[HistoryManager] = None
        self.aux_tools: Optional[AuxTools] = None
        self.report_importer: Optional[ReportImportEngine] = None
        self.knowledge_store: Optional[KnowledgeBaseStore] = None
        self.skill_manager: Optional[SkillManager] = None
        self.usage_store: Optional[UsageStatsStore] = None

        self._log_buffer: list[str] = []

    def _log(self, message: str, level: str = "INFO") -> None:
        line = f"[{level}] {message}"
        self._log_buffer.append(line)
        # 限制缓冲区,避免占用内存
        if len(self._log_buffer) > 2000:
            del self._log_buffer[:1000]
        print(line, flush=True)

    def initialize(self) -> None:
        if self._initialized:
            return
        with self._lock:
            if self._initialized:
                return

            self.runtime_paths = get_runtime_paths()
            self.config_mgr = ConfigManager(self.runtime_paths.base_data_root)
            self.api_client = APIClient(self.config_mgr, log_callback=self._log)
            self.prompt_center = PromptCenter(self.config_mgr)
            self.polisher = AcademicPolisher(self.api_client, self.prompt_center)
            self.paper_writer = PaperWriter(self.api_client, self.prompt_center)
            self.ai_reducer = AIReducer(self.api_client, self.prompt_center)
            self.plagiarism = PlagiarismReducer(self.api_client, self.prompt_center)
            self.corrector = IntelligentCorrector(self.api_client, self.prompt_center)
            self.history_mgr = HistoryManager(self.runtime_paths.base_data_root)
            self.aux_tools = AuxTools(self.api_client)
            self.report_importer = ReportImportEngine(log_callback=self._log)
            self.knowledge_store = KnowledgeBaseStore(self.runtime_paths.base_data_root, log_callback=self._log)
            self.skill_manager = SkillManager(self.config_mgr, api_client=self.api_client, log_callback=self._log)
            self.usage_store = UsageStatsStore(self.runtime_paths.base_data_root, config_mgr=self.config_mgr)

            self._log(
                f"backend initialized · data_root={self.runtime_paths.data_root}",
                level="INFO",
            )
            self._initialized = True

    def recent_logs(self, limit: int = 100) -> list[str]:
        return list(self._log_buffer[-limit:])


# 全局单例
services = _ServiceContainer()

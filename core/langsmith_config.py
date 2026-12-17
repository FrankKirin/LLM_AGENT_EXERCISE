"""deprecated shim：转发到 infra.langsmith_config。

P1 目录收敛后旧路径 core.* 已迁至新位置（apps/domain/capabilities/infra）。
本壳仅为让 examples/ scripts/ 归档脚本保持可导入，新代码请勿使用。
"""
from infra.langsmith_config import *

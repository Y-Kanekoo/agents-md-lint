"""AIエージェント向け指示書の静的検査。"""

from typing import Final

__version__ = "0.1.0"
TOOL_NAME: Final = "agents-md-lint"  # SARIF のツール名と、抑制コメント・設定ファイル名の元。
CONFIG_FILE: Final = f".{TOOL_NAME}.toml"
REPOSITORY_URI: Final = "https://github.com/Y-Kanekoo/agents-md-lint"

"""コマンドラインの入出力。"""

import argparse
import codecs
import io
import json
import sys
from collections.abc import Iterator
from contextlib import contextmanager, suppress
from pathlib import Path

from agents_md_lint import CONFIG_FILE
from agents_md_lint.catalog import (
    DEFAULT_LANG,
    LANGS,
    UI,
    Lang,
    LocalizedError,
    LocalizedValueError,
    render,
)
from agents_md_lint.core import Config, lint
from agents_md_lint.sarif import to_sarif


def _requested_lang(argv: list[str] | None) -> Lang:
    """ヘルプにも言語を反映するため、本体の解析より先に --lang だけを読む。

    不正な値や値の欠落は既定値で続行し、本体の解析でエラーにする。
    """
    parser = argparse.ArgumentParser(add_help=False, allow_abbrev=False)
    parser.add_argument("--lang", nargs="?")
    value = parser.parse_known_args(argv)[0].lang
    return next((lang for lang in LANGS if lang == value), DEFAULT_LANG)


@contextmanager
def _escape_unencodable_output() -> Iterator[None]:
    r"""端末の文字コードにない文字を \xNN などで表示し、例外による終了コード 1 を防ぐ。

    標準エラーは Python の既定で同じ動作をする。呼び出し元のプロセスに影響を残さないよう、
    終了時に元の設定へ戻す。
    """
    stream = sys.stdout
    if not isinstance(stream, io.TextIOWrapper):  # StringIO などへの差し替えでは変換が起きない。
        yield
        return
    errors = stream.errors
    stream.reconfigure(errors="backslashreplace")
    try:
        yield
    finally:
        # 設定の変更時に、バッファに残った出力が書き出される。その失敗（head が先に閉じた、
        # 空き容量がないなど）は、従来どおり Python の終了処理に任せる（終了コード 120）。
        # バッファに収まらない出力や PYTHONUNBUFFERED の指定時は、ここより前の print で失敗し、
        # 従来どおり例外による終了コード 1 になる。
        with suppress(OSError):
            stream.reconfigure(errors=errors)


def _print_json(data: object, indent: int | None = None) -> None:
    r"""UTF-8 以外の標準出力では ASCII にする。\xNN や \UNNNNNNNN は JSON の構文にない。"""
    # 文字列のまま保持する StringIO では None になる。標準出力そのものがない場合もある。
    # 独自のストリームでは、空や未知の名前もありうる。未知の場合は、安全のため ASCII にする。
    encoding = getattr(sys.stdout, "encoding", None)
    try:
        is_utf8 = not encoding or codecs.lookup(encoding).name == "utf-8"
    except LookupError:
        is_utf8 = False
    print(json.dumps(data, ensure_ascii=not is_utf8, indent=indent))


def main(argv: list[str] | None = None) -> int:
    with _escape_unencodable_output():
        return _run(argv)


def _run(argv: list[str] | None) -> int:
    help_lang = _requested_lang(argv)
    parser = argparse.ArgumentParser(description=UI["help"].get(help_lang))
    parser.add_argument("path", nargs="?", default=".", help=UI["help_path"].get(help_lang))
    parser.add_argument(
        "--format",
        choices=("text", "json", "sarif"),
        default="text",
        help=UI["help_format"].get(help_lang),
    )
    parser.add_argument(
        "--max-age-days", type=int, default=365, help=UI["help_max_age_days"].get(help_lang)
    )
    parser.add_argument("--config", type=Path, help=UI["help_config"].get(help_lang))
    parser.add_argument(
        "--lang", choices=LANGS, default=DEFAULT_LANG, help=UI["help_lang"].get(help_lang)
    )
    args = parser.parse_args(argv)
    lang: Lang = args.lang
    try:
        root = Path(args.path)
        if not root.exists():
            raise LocalizedValueError("path_missing", path=root)
        if args.max_age_days < 0:
            raise LocalizedValueError("max_age_days")
        config_path = args.config or (root.parent if root.is_file() else root) / CONFIG_FILE
        config = Config.read(config_path) if args.config or config_path.exists() else Config()
        findings = lint(root, config, args.max_age_days, lang=lang)
        sarif = to_sarif(findings, root, lang=lang) if args.format == "sarif" else None
    except (OSError, ValueError, TypeError) as error:
        reason = error.localized(lang) if isinstance(error, LocalizedError) else str(error)
        message = render(UI["failed"], lang, reason=reason)
        if args.format == "json":
            _print_json({"error": message})
        else:
            print(message, file=sys.stderr)
        return 2
    if args.format == "json":
        _print_json([finding.to_dict() for finding in findings], indent=2)
    elif sarif is not None:
        # SARIF は UTF-8 必須のため、標準出力の文字コードに左右されない ASCII で出力する。
        print(json.dumps(sarif, indent=2))
    elif findings:
        for finding in findings:
            label = UI[finding.severity].get(lang)
            print(f"{finding.file}:{finding.line}: {label} {finding.rule_id} {finding.message}")
            print("  " + render(UI["hint"], lang, hint=finding.hint))
        print(render(UI["count"], lang, count=len(findings)))
    else:
        print(UI["no_findings"].get(lang))
    return int(any(finding.severity == "error" for finding in findings))

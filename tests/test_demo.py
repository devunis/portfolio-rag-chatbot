import subprocess
import sys


def test_demo_cli_uses_only_local_fictional_keyword_evidence() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "app.demo", "온실 기록장은 무엇인가요?"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
        env={"PYTHONUTF8": "1"},
    )
    assert "가상 자료 데모 · 키워드 검색 · AI 생성 아님" in result.stdout
    assert "습도와 온도" in result.stdout
    assert "근거: 온실 기록장 (sample:greenhouse)" in result.stdout
    assert "버스 노선" not in result.stdout


def test_demo_returns_no_evidence_for_unknown_subject() -> None:
    result = subprocess.run(
        [sys.executable, "-m", "app.demo", "양자컴퓨터"],
        check=True,
        capture_output=True,
        text=True,
        timeout=10,
        env={"PYTHONUTF8": "1"},
    )
    assert "관련 근거를 찾지 못했어요" in result.stdout
    assert "근거:" not in result.stdout

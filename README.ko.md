![Folded green paper on a dark forest background](docs/ravifold-cover.webp)

# Ravifold Context Meter · 라피폴드

[English](README.md) · [v0.1.2 다운로드](https://github.com/shinkim99/codex-context-meter/releases/tag/v0.1.2) · [라피폴드 도구 모음](https://github.com/shinkim99/ravifold-workflow-skills/blob/main/README.ko.md)

**라피폴드(Ravifold) 제작** · Codex + Claude Code

코딩 중 실효 한도까지 남은 토큰을 작은 Windows 팝업에서 바로 확인하세요. 브라우저 패널과 `status`는 80% 참고선까지의 여유와 초과분도 토큰으로 표시합니다.

![한글과 영어로 사용률을 표시하는 우상단 Windows 팝업](docs/context-popup.png)

<details>
<summary>큰 브라우저 패널 보기</summary>

![실효 한도와 80% 기준선까지 남은 토큰을 표시하는 브라우저 패널](docs/context-headroom.png)

</details>

80% 선은 참고값입니다. 표시값은 마지막 측정 시점 기준입니다. 모델 요청이 들어가면 값이 바뀔 수 있고, 컨텍스트 압축 직후에는 새 측정을 기다립니다. 예를 들어 최근 입력 75,122토큰, 실효 한도 475,000토큰이라면 남은 토큰은 399,878, 80% 선까지는 304,878토큰입니다.

## 다운로드

| 사용하는 앱 | 다운로드 | 압축을 풀어 옮길 위치 |
| --- | --- | --- |
| Codex | [Codex용 ZIP](https://github.com/shinkim99/codex-context-meter/releases/latest/download/codex-context-meter.zip) | `~/.agents/skills/` |
| Claude Code | [Claude Code용 ZIP](https://github.com/shinkim99/codex-context-meter/releases/latest/download/claude-context-meter.zip) | `~/.claude/skills/` |

압축을 푼 뒤 `SKILL.md`가 들어 있는 스킬 폴더를 통째로 옮기세요. Python 3.9 이상이 필요합니다. Windows 팝업은 Tk를 사용하며, `python -m tkinter`로 설치 여부를 확인할 수 있습니다. 스킬이 보이지 않으면 앱에서 새 세션을 여세요. [릴리스와 SHA-256 체크섬](https://github.com/shinkim99/codex-context-meter/releases)

## 열기와 닫기

| 동작 | Codex | Claude Code |
| --- | --- | --- |
| 수치 조회 | `$codex-context-meter status` | `/claude-context-meter status` |
| 작은 Windows 팝업 | `$codex-context-meter popup` | `/claude-context-meter popup` |
| 큰 패널 | `$codex-context-meter panel` | `/claude-context-meter panel` |
| 닫기 | `$codex-context-meter close` | `/claude-context-meter close` |

Windows에서 `open`을 요청하면 작은 팝업이 기본으로 열립니다. 팝업은 닫거나 연결된 작업 창을 종료할 때까지 유지됩니다. **큰 창 · Panel**로 넓혀 볼 수 있고 ×로 닫을 수 있습니다. 큰 패널에서 **한국어**, **English**, **한국어 · English**를 선택하세요. 팝업은 스킬에 원하는 언어를 말하거나 `--language en`, `ko`, `both`를 지정해서 열 수 있습니다.

**Codex** 팝업은 현재 보이는 채팅 제목이 로컬 채팅 하나와 일치할 때 그 채팅을 따라갑니다. 제목이 겹치거나 확인되지 않으면 측정 대기로 표시합니다. `popup --pinned`를 쓰면 선택한 채팅을 계속 봅니다. 큰 패널은 지원되는 Codex 데스크톱에서 오른쪽에 열 수 있습니다.

**Claude Code** 팝업은 **세션 고정**이라고 표시합니다. 다른 세션의 팝업을 요청하면 이전 Claude Code 팝업을 교체합니다. 설치 후 [상태 표시줄 연결](skills/claude-context-meter/SETUP.md)이 필요합니다. 예시 상태 줄 데이터로 어댑터를 시험했으며, 실제 Claude Code 세션의 콜백 설정 전환은 아직 확인하지 않았습니다. 기본 `/context` 명령은 그대로 쓸 수 있습니다.

로컬 브라우저 페이지는 이 컴퓨터의 `127.0.0.1`에서 토큰 수와 측정 시각만 제공합니다. API 키나 추가 Python 패키지는 필요하지 않습니다.

상세 CLI 사용법과 빌드·테스트는 [영어 README](README.md)를 참고하세요. 라이선스는 [MIT](LICENSE)입니다. 도움이 됐다면 GitHub 별로 알려주세요.

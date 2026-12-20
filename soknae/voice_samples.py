#!/usr/bin/env python3
"""인생속내 목소리 비교 (2026-12-15 핑포: "여자 목소리인데 AI 티 나게 딱딱하다, 더 사람 같은 목소리 없나").
같은 문장을 여러 목소리로 만들어 soknae/data/voice/ 에 mp3 로 저장한다.
  edge-tts (무료): 선희 기본·느리게, 여러 나라 '다국어' 여자 목소리가 한국어로 읽기
  Gemini TTS (무료 키): 말투를 글로 지시할 수 있는 목소리 (Gacrux=성숙, Sulafat=따뜻, Achernar=부드러움, Kore=단단)
"""
import asyncio, base64, json, os, subprocess, sys, wave
import requests

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "voice")
os.makedirs(OUT, exist_ok=True)
TEXT = ("저는 올해 예순일곱이 된 정미경입니다. 스물넷 봄에, 경상북도 안동의 오래된 종갓집으로 시집을 왔습니다. "
        "시집온 첫날 아침이었습니다. 새벽 다섯 시도 안 됐는데, 방문 밖에서 시어머니 목소리가 들렸습니다. "
        "“큰애야, 해가 중천에 뜨겠다. 언제까지 누워 있을 기고?” "
        "저는 허둥지둥 일어나 부엌으로 나갔습니다.")
results = {}


def mp3(src, dst, extra=None):
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error", *(extra or []), "-i", src, "-ar", "24000", "-ac", "1",
                    "-b:a", "96k", dst], check=True)


async def edge(name, voice, rate="+0%", pitch="+0Hz"):
    import edge_tts
    p = os.path.join(OUT, f"{name}.mp3")
    try:
        await edge_tts.Communicate(TEXT, voice, rate=rate, pitch=pitch).save(p)
        results[name] = "ok" if os.path.getsize(p) > 1000 else "빈 파일"
    except Exception as e:  # noqa: BLE001
        results[name] = f"실패: {e}"


def gemini(name, voice, style):
    key = os.environ.get("GEMINI_API_KEY", "").strip()
    if not key:
        results[name] = "키 없음"; return
    prompt = f"{style}\n\n{TEXT}"
    for model in ("gemini-2.5-flash-preview-tts", "gemini-2.5-pro-preview-tts", "gemini-2.5-flash-tts"):
        try:
            r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={key}",
                              json={"contents": [{"parts": [{"text": prompt}]}],
                                    "generationConfig": {"responseModalities": ["AUDIO"],
                                                         "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
                              timeout=180)
            d = r.json()
            part = d["candidates"][0]["content"]["parts"][0]["inlineData"]
            pcm = base64.b64decode(part["data"])
            wav = f"/tmp/{name}.wav"
            with wave.open(wav, "wb") as w:
                w.setnchannels(1); w.setsampwidth(2); w.setframerate(24000); w.writeframes(pcm)
            mp3(wav, os.path.join(OUT, f"{name}.mp3"))
            results[name] = f"ok ({model})"
            return
        except Exception as e:  # noqa: BLE001
            results[name] = f"실패 {model}: {str(r.text if 'r' in dir() else e)[:200]}"


async def round4():
    """2026-12-20 핑포: 유료 목소리 부담 → 무료로. 3번 에바를 좀 낮고 느리게 (edge 무료, 제미나이 안 씀)."""
    await edge("11_에바_느리고낮게", "en-US-AvaMultilingualNeural", "-8%", "-6Hz")
    await edge("12_에바_더느리고더낮게", "en-US-AvaMultilingualNeural", "-15%", "-10Hz")


async def main():
    await edge("01_선희_기본", "ko-KR-SunHiNeural", "+0%", "-2Hz")
    await edge("02_선희_느리고낮게", "ko-KR-SunHiNeural", "-8%", "-6Hz")
    await edge("03_다국어_에바", "en-US-AvaMultilingualNeural")
    await edge("04_다국어_엠마", "en-US-EmmaMultilingualNeural")
    await edge("05_다국어_세라피나", "de-DE-SeraphinaMultilingualNeural")
    await edge("06_다국어_비비안", "fr-FR-VivienneMultilingualNeural")
    style = ("다음 글을 예순일곱 살 한국 여성이 라디오에서 자기 인생 이야기를 들려주듯 읽어 주세요. "
             "차분하고 따뜻하게, 조금 느리게, 문장 사이에 자연스럽게 숨을 쉬면서. 따옴표 안의 말은 경상도 시어머니 말투로 살짝 바꿔서.")
    for name, v in (("07_제미나이_가크룩스_성숙", "Gacrux"), ("08_제미나이_술라팟_따뜻", "Sulafat"),
                    ("09_제미나이_아케르나르_부드러움", "Achernar"), ("10_제미나이_코레_단단", "Kore")):
        gemini(name, v, style)

# request.txt 에 "4차" 가 있으면 4차(무료 에바 변형)만 만든다 — 1차 샘플·제미나이는 다시 만들지 않음
REQ = open(os.path.join(OUT, "request.txt"), encoding="utf-8").read() if os.path.exists(os.path.join(OUT, "request.txt")) else ""
ROUND4 = "4차" in REQ
asyncio.run(round4() if ROUND4 else main())
print(json.dumps(results, ensure_ascii=False, indent=1))
json.dump(results, open(os.path.join(OUT, "results4.json" if ROUND4 else "results.json"), "w"), ensure_ascii=False, indent=1)

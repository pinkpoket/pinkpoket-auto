#!/usr/bin/env python3
"""인생속내 목소리 3차 (2026-12-16 핑포: 15초 '그런데 다음 날'부터 거칠다).
원인 추정: 말투 지시의 '예순 후반 여성'을 따라 쉰 소리를 냄 → 나이 흉내 없이 맑게 읽게 바꾼 지시로 짧게 비교."""
import base64, json, os, subprocess
import requests

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "voice3")
os.makedirs(OUT, exist_ok=True)
KEY = os.environ.get("GEMINI_TTS_API_KEY", "").strip()
TEXT = ("시어머니 장례식장에서, 동서는 땅문서를 흔들며 웃었습니다.\n"
        "그런데 다음 날, 변호사가 꺼낸 누런 봉투 하나에 동서의 얼굴이 하얗게 질렸습니다.\n"
        "그리고 마지막 장독 뚜껑을 연 날, 저는 마흔세 해 만에 시어머니의 진짜 속내를 알게 되었습니다.")
OLD = ("다음 글을 예순 후반의 한국 여성이 라디오에서 자기 인생 이야기를 들려주듯 읽어 주세요. "
       "차분하고 따뜻하게, 조금 느리게, 한 줄이 끝날 때마다 자연스럽게 잠깐 쉬면서 읽어 주세요. "
       "따옴표 안의 말은 그 사람 말투를 살려서 읽고, 글을 빼거나 덧붙이지 말고 그대로 읽어 주세요.")
NEW = ("다음 글을 라디오 사연 진행자가 듣는 분께 이야기를 들려주듯 읽어 주세요. "
       "목소리는 맑고 부드럽고 편안하게, 처음부터 끝까지 같은 목소리로 읽어 주세요. "
       "나이 든 목소리를 흉내 내지 말고, 쉰 소리나 갈라지는 소리, 떨리는 소리, 속삭이는 소리는 내지 마세요. "
       "긴장되는 대목에서도 목소리를 긁지 말고 속도와 쉼으로만 분위기를 살려 주세요. "
       "조금 느리게, 한 줄이 끝날 때마다 잠깐 쉬고, 글을 빼거나 덧붙이지 말고 그대로 읽어 주세요.")
res = {}


def gemini(name, voice, style):
    if os.path.exists(os.path.join(OUT, f"{name}.mp3")):
        res[name] = "이미 있음"; return
    for model in ("gemini-2.5-flash-tts", "gemini-2.5-flash-preview-tts"):
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={KEY}",
                          json={"contents": [{"parts": [{"text": style + "\n\n" + TEXT}]}],
                                "generationConfig": {"responseModalities": ["AUDIO"],
                                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
                          timeout=180)
        if r.status_code == 404:
            continue
        if '"finishReason": "OTHER"' in r.text:  # 가끔 빈 답 → 한 번 더
            r = requests.post(r.request.url, data=r.request.body, headers={"Content-Type": "application/json"}, timeout=180)
        try:
            pcm = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
            open("/tmp/g.pcm", "wb").write(pcm)
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-f", "s16le", "-ar", "24000", "-ac", "1", "-i", "/tmp/g.pcm",
                            "-b:a", "128k", os.path.join(OUT, f"{name}.mp3")], check=True)
            res[name] = f"ok ({model})"
        except Exception:  # noqa: BLE001
            res[name] = f"실패 {r.status_code}: {r.text[:200]}"
        return


gemini("1_지금방식_가크룩스", "Gacrux", OLD)
gemini("2_새지시_가크룩스", "Gacrux", NEW)
gemini("3_새지시_아케르나르", "Achernar", NEW)
print(json.dumps(res, ensure_ascii=False, indent=1))
json.dump(res, open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1)

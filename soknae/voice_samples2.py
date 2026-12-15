#!/usr/bin/env python3
"""인생속내 목소리 비교 2차 (2026-12-15): 목소리 전용 유료 키(GEMINI_TTS_API_KEY) 확인 +
제미나이 7번(Gacrux) vs 구글 Chirp 3 HD 여자 목소리. 결과: soknae/data/voice2/ (키 값은 남기지 않음)"""
import base64, json, os, subprocess, wave
import requests

OUT = os.path.join(os.path.dirname(os.path.abspath(__file__)), "data", "voice2")
os.makedirs(OUT, exist_ok=True)
KEY = os.environ.get("GEMINI_TTS_API_KEY", "").strip()
TEXT = ("저는 올해 예순일곱이 된 정미경입니다. 스물넷 봄에, 경상북도 안동의 오래된 종갓집으로 시집을 왔습니다. "
        "시집온 첫날 아침이었습니다. 새벽 다섯 시도 안 됐는데, 방문 밖에서 시어머니 목소리가 들렸습니다. "
        "“큰애야, 해가 중천에 뜨겠다. 언제까지 누워 있을 기고?” "
        "저는 허둥지둥 일어나 부엌으로 나갔습니다.")
STYLE = ("다음 글을 예순 후반의 한국 여성이 라디오에서 자기 인생 이야기를 들려주듯 읽어 주세요. "
         "차분하고 따뜻하게, 조금 느리게, 한 줄이 끝날 때마다 자연스럽게 잠깐 쉬면서 읽어 주세요. "
         "따옴표 안의 말은 그 사람 말투를 살려서 읽고, 글을 빼거나 덧붙이지 말고 그대로 읽어 주세요.")
res = {"key_set": bool(KEY), "key_prefix": KEY[:3] if KEY else ""}


def to_mp3(src, dst, raw=False):
    cmd = ["ffmpeg", "-y", "-loglevel", "error"]
    cmd += (["-f", "s16le", "-ar", "24000", "-ac", "1"] if raw else []) + ["-i", src, "-ar", "24000", "-ac", "1", "-b:a", "96k", dst]
    subprocess.run(cmd, check=True)


def gemini(name, voice):
    for model in ("gemini-2.5-flash-preview-tts", "gemini-2.5-flash-tts"):
        r = requests.post(f"https://generativelanguage.googleapis.com/v1beta/models/{model}:generateContent?key={KEY}",
                          json={"contents": [{"parts": [{"text": STYLE + "\n\n" + TEXT}]}],
                                "generationConfig": {"responseModalities": ["AUDIO"],
                                                     "speechConfig": {"voiceConfig": {"prebuiltVoiceConfig": {"voiceName": voice}}}}},
                          timeout=180)
        if r.status_code == 404:
            continue
        try:
            pcm = base64.b64decode(r.json()["candidates"][0]["content"]["parts"][0]["inlineData"]["data"])
            open("/tmp/g.pcm", "wb").write(pcm)
            to_mp3("/tmp/g.pcm", os.path.join(OUT, f"{name}.mp3"), raw=True)
            res[name] = f"ok ({model})"
        except Exception:  # noqa: BLE001
            res[name] = f"실패 {r.status_code}: {r.text[:300]}"
        return


def chirp(name, voice, rate=None):
    cfg = {"audioEncoding": "MP3"}
    if rate:
        cfg["speakingRate"] = rate
    r = requests.post(f"https://texttospeech.googleapis.com/v1/text:synthesize?key={KEY}",
                      json={"input": {"text": TEXT}, "voice": {"languageCode": "ko-KR", "name": voice}, "audioConfig": cfg},
                      timeout=120)
    try:
        open(os.path.join(OUT, f"{name}.mp3"), "wb").write(base64.b64decode(r.json()["audioContent"]))
        res[name] = "ok"
    except Exception:  # noqa: BLE001
        res[name] = f"실패 {r.status_code}: {r.text[:300]}"


# 사용 가능한 한국어 Chirp 3 HD 여자 목소리 목록
try:
    v = requests.get(f"https://texttospeech.googleapis.com/v1/voices?languageCode=ko-KR&key={KEY}", timeout=60).json()
    res["chirp_voices"] = [x["name"] + ":" + x.get("ssmlGender", "") for x in v.get("voices", []) if "Chirp3-HD" in x["name"]]
    if "error" in v:
        res["voices_error"] = str(v["error"])[:300]
except Exception as e:  # noqa: BLE001
    res["voices_error"] = str(e)[:300]

gemini("A_제미나이_7번_가크룩스", "Gacrux")
chirp("B_구글HD_가크룩스", "ko-KR-Chirp3-HD-Gacrux")
chirp("C_구글HD_가크룩스_느리게", "ko-KR-Chirp3-HD-Gacrux", 0.9)
chirp("D_구글HD_술라팟", "ko-KR-Chirp3-HD-Sulafat")
chirp("E_구글HD_아케르나르", "ko-KR-Chirp3-HD-Achernar")
chirp("F_구글HD_빈데미아트릭스", "ko-KR-Chirp3-HD-Vindemiatrix")
print(json.dumps(res, ensure_ascii=False, indent=1))
json.dump(res, open(os.path.join(OUT, "results.json"), "w"), ensure_ascii=False, indent=1)

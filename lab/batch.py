"""Azure читает много слов одним запросом: у бесплатного ключа их 20 в минуту, а не 20 слов. Между словами — секунда тишины, по ней и режем."""
import asyncio
from html import escape
import numpy as np
from tutor.speech import azure
PACK = 18
gate = asyncio.Lock()


async def read(http, voice, words, rate="0%", sr=16000):
    """→ [(слово, звук int16)]. Кусков вышло не столько, сколько слов, — делим список пополам и читаем заново."""
    url, h = azure("tts.speech.microsoft.com/cognitiveservices/v1"); say = lambda w: escape(w[0].upper() + w[1:] + ("" if w[-1] in ".!?" else "."))
    ssml = f'<speak version="1.0" xmlns="http://www.w3.org/2001/10/synthesis" xml:lang="{voice[:5]}"><voice name="{voice}"><prosody rate="{rate}">' + "".join(f"<p><s>{say(w)}</s></p><break time='1100ms'/>" for w in words) + "</prosody></voice></speak>"
    for _ in range(6):
        async with gate: await asyncio.sleep(3.1)      # ответа ждём, уже не держа очередь
        r = await http.post(url, headers=h | {"Content-Type": "application/ssml+xml", "X-Microsoft-OutputFormat": f"raw-{sr // 1000}khz-16bit-mono-pcm", "User-Agent": "speech-client"}, content=ssml.encode())
        if r.status_code == 200: break
        if r.status_code != 429: print("Azure", voice, r.status_code, r.text[:80]); return []
        await asyncio.sleep(20)
    else: return []
    x = np.frombuffer(r.content, np.int16); loud = np.abs(x.astype(np.int32)) > 90; k = sr // 10; runs = []
    for i in range(0, len(x), k):                      # куски, между которыми не меньше 0,6 с тишины
        if loud[i:i + k].any():
            if runs and i - runs[-1][1] < 6 * k: runs[-1][1] = i + k
            else: runs.append([i, i + k])
    if len(runs) != len(words):
        if len(words) == 1: return [(words[0], x[runs[0][0]:runs[-1][1]])] if runs else []
        m = len(words) // 2; return await read(http, voice, words[:m], rate, sr) + await read(http, voice, words[m:], rate, sr)
    return [(w, x[max(0, a - k // 2):b + k // 2]) for w, (a, b) in zip(words, runs)]


async def read_all(http, voice, words, rate="0%", sr=16000):
    z = await asyncio.gather(*(read(http, voice, words[i:i + PACK], rate, sr) for i in range(0, len(words), PACK))); return [q for p in z for q in p]

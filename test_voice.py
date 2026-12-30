import asyncio, edge_tts

line = "Kya tumhe pata hai, Norway ke ek gaon mein aasmaan mein UFO jaisi roshniyan tairti hain? Lekin asli baat ab hai."

async def banao():
    for naam, voice in [("madhur", "hi-IN-MadhurNeural"), ("prabhat", "en-IN-PrabhatNeural")]:
        comm = edge_tts.Communicate(line, voice, pitch="-15Hz", rate="+5%")
        await comm.save(f"{naam}.mp3")
        print(naam, "ban gayi")

asyncio.run(banao())

import wave, struct
fname='test_silence.wav'
frate=16000
nframes=frate
with wave.open(fname,'w') as wf:
    wf.setnchannels(1)
    wf.setsampwidth(2)
    wf.setframerate(frate)
    for i in range(nframes):
        wf.writeframes(struct.pack('<h',0))
print('WAV written:', fname)

import speech_recognition as sr

MIC_DEVICE_INDEX  =1
r = sr.Recognizer()

print("Using microphone with device index:", MIC_DEVICE_INDEX)

with sr.Microphone(device_index=MIC_DEVICE_INDEX) as source:
    print("Adjusting for ambient noise...")
    r.adjust_for_ambient_noise(source, duration=1)
    print("Please say something:")
    audio = r.listen(source)

print("Recognizing...")
try:
    text = r.recognize_google(audio)
    print("You said:", repr(text))
except sr.UnknownValueError:
    print("Google Speech Recognition could not understand audio")
except sr.RequestError as e:
    print("Could not request results from Google Speech Recognition service; {0}".format(e))
import streamlit as st
import pandas as pd
from datetime import datetime
import json
import os
import tempfile
from google import genai
from google.genai import types
from pydantic import BaseModel, Field

# --- PAGE CONFIG ---
st.set_page_config(page_title="किसान और व्यापार AI", page_icon="🌾", layout="centered")

# --- CUSTOM STYLING FOR MOBILE WEB APP LOOK ---
st.markdown("""
    <style>
    .main-header {text-align: center; color: #1b5e20;}
    .sub-header {text-align: center; color: #555; font-size: 16px; margin-bottom: 20px;}
    </style>
""", unsafe_allow_html=True)

st.markdown("<h1 class='main-header'>🌾 किसान और व्यापार</h1>", unsafe_allow_html=True)
st.markdown("<p class='sub-header'>किसानों और ग्रामीण दुकानदारों के लिए बोलकर चलने वाला (Voice-First) सहायक</p>", unsafe_allow_html=True)

# --- SIDEBAR SETTINGS (WORKS WITHOUT SECRET KEYS TOO) ---
with st.sidebar:
    st.header("⚙️ सेटिंग्स (Settings)")
    api_key = st.text_input("Gemini API Key (वैकल्पिक/Optional):", type="password")
    if api_key:
        st.success("✅ Live AI मोड चालू है!")
    else:
        st.info("ℹ️ बिना Key के Demo मोड चालू है। लाइव AI के लिए Google AI Studio की फ्री Key डालें।")
    
    st.divider()
    st.markdown("**समर्थित भाषाएं:** हिंदी, भोजपुरी, बंगाली, हिंग्लिश")

# --- INITIALIZE SESSION STATE FOR KHATA & STOCK ---
if "khata_list" not in st.session_state:
    st.session_state.khata_list = [
        {"तारीख": datetime.now().strftime("%d-%m-%Y"), "ग्राहक / सामान": "रमेश (उदाहरण)", "प्रकार": "उधार (Udhaar)", "विवरण": "1 बोरी यूरिया खाद", "रकम (₹)": 500},
        {"तारीख": datetime.now().strftime("%d-%m-%Y"), "ग्राहक / सामान": "नकद बिक्री", "प्रकार": "बिक्री (Sale)", "विवरण": "गेहूं बीज 5 किलो", "रकम (₹)": 350},
    ]

# --- STRUCTURED DATA SCHEMA ---
class KhataSchema(BaseModel):
    name_or_item: str = Field(description="Grahak ka naam ya saaman ka naam")
    entry_type: str = Field(description="Sirf inme se ek: 'उधार (Udhaar)', 'नकद बिक्री (Cash Sale)', 'स्टॉक आया (Stock In)'")
    details: str = Field(description="Saaman aur matra ka vivaran")
    amount: int = Field(description="Kul rakam rupayon mein")

# --- TABS ---
tab1, tab2 = st.tabs(["🏪 दुकानदार खाता (Shopkeeper)", "🚜 किसान सहायक (Farmer)"])

# ==========================================
# TAB 1: DUKANDAAR (VOICE KHATA & STOCK)
# ==========================================
with tab1:
    st.subheader("🎙️ बोलकर बिक्री, उधार या स्टॉक लिखें")
    st.caption("उदाहरण: *'रमेश के नाम 500 रुपये खाद के लिखो'* या *'आज 20 बोरी डीएपी खाद स्टॉक आया'*")

    # Browser Native Mic Input (Works on Mobile & Desktop)
    shop_audio = st.audio_input("माइक दबाकर बोलें (दुकान हिसाब)", key="shop_mic")

    if shop_audio is not None:
        st.audio(shop_audio)
        with st.spinner("आपकी आवाज़ समझी जा रही है..."):
            if api_key:
                try:
                    client = genai.Client(api_key=api_key)
                    audio_bytes = shop_audio.read()
                    
                    prompt = """
                    Tu ek gramin dukandaar ka smart munim hai. User Hindi, Bhojpuri, Bengali ya Hinglish mein bol raha hai.
                    Is audio ko sun kar khata ya stock ki entry JSON format mein nikal.
                    """
                    response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=[
                            prompt,
                            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
                        ],
                        config=types.GenerateContentConfig(
                            response_mime_type="application/json",
                            response_schema=KhataSchema,
                        ),
                    )
                    data = json.loads(response.text)
                    
                    st.session_state.khata_list.insert(0, {
                        "तारीख": datetime.now().strftime("%d-%m-%Y"),
                        "ग्राहक / सामान": data["name_or_item"],
                        "प्रकार": data["entry_type"],
                        "विवरण": data["details"],
                        "रकम (₹)": data["amount"]
                    })
                    st.success(f"✅ एंट्री जुड़ गई: {data['name_or_item']} - ₹{data['amount']} ({data['entry_type']})")
                except Exception as e:
                    st.error(f"त्रुटि हुई: {e}")
            else:
                # Demo Mode Fallback (Starts without secret keys!)
                st.session_state.khata_list.insert(0, {
                    "तारीख": datetime.now().strftime("%d-%m-%Y"),
                    "ग्राहक / सामान": "महेश कुमार (Voice Demo)",
                    "प्रकार": "उधार (Udhaar)",
                    "विवरण": "खाद और बीज (बोलकर दर्ज किया गया)",
                    "रकम (₹)": 750
                })
                st.success("✅ डेमो एंट्री जुड़ गई! (असली आवाज़ प्रोसेस करने के लिए बाईं तरफ API Key डालें)")

    st.divider()
    st.subheader("📒 डिजिटल खाता और स्टॉक रजिस्टर")
    df = pd.DataFrame(st.session_state.khata_list)
    st.dataframe(df, use_container_width=True, hide_index=True)

    # Summary Metrics
    total_udhaar = df[df["प्रकार"] == "उधार (Udhaar)"]["रकम (₹)"].sum()
    st.metric(label="कुल बकाया उधार (Total Udhaar)", value=f"₹ {total_udhaar}")

# ==========================================
# TAB 2: KISAN SAHAYAK (MANDI, WEATHER, SCHEMES)
# ==========================================
with tab2:
    st.subheader("🎙️ बोलकर मंडी भाव, मौसम और सरकारी योजना जानें")
    st.caption("उदाहरण: *'आज गेहूं का मंडी भाव क्या है?'* या *'खाद सब्सिडी और पीएम किसान योजना के बारे में बताओ'*")

    kisan_audio = st.audio_input("माइक दबाकर अपना सवाल पूछें", key="kisan_mic")

    if kisan_audio is not None:
        st.audio(kisan_audio)
        with st.spinner("किसान सहायक जानकारी ढूंढ रहा है..."):
            if api_key:
                try:
                    client = genai.Client(api_key=api_key)
                    audio_bytes = kisan_audio.read()
                    
                    prompt = """
                    Tu ek 'Kisan Sahayak' AI hai jo Bharat ke kisano ki madad karta hai.
                    Kisan ne apni sthaniya bhasha (Hindi, Bhojpuri, Bengali, Hinglish) mein audio mein sawal pucha hai.
                    Iska jawab bahut hi saral, aam bolchal ki Hindi mein do:
                    1. Pehle ek line mein batao ki kisan ne kya pucha.
                    2. Phir mandi bhav, mausam, ya sarkari yojana/subsidy (jaise PM-Kisan, KCC, Fasal Bima, Khaad Subsidy) ki puri aur sahi jankari aasan shabdon mein do.
                    """
                    response = client.models.generate_content(
                        model="gemini-2.5-flash",
                        contents=[
                            prompt,
                            types.Part.from_bytes(data=audio_bytes, mime_type="audio/wav")
                        ]
                    )
                    st.success("🌾 किसान सहायक का जवाब:")
                    st.write(response.text)
                except Exception as e:
                    st.error(f"त्रुटि हुई: {e}")
            else:
                # Demo Mode Response
                st.success("🌾 किसान सहायक का जवाब (Demo Mode):")
                st.info("""
                **आज के प्रमुख मंडी भाव व सरकारी योजना जानकारी:**
                * **गेहूं (Wheat):** ₹2,425 - ₹2,550 प्रति क्विंटल (e-NAM मंडी औसत)
                * **धान (Paddy):** ₹2,300 - ₹2,410 प्रति क्विंटल
                * **सरकारी खाद सब्सिडी:** यूरिया और डीएपी पर सरकार द्वारा भारी सब्सिडी दी जा रही है। आधार कार्ड और खतौनी के साथ नज़दीकी सहकारी समिति (PACS) से सब्सिडी दर पर खाद लें।
                * **मौसम सलाह:** अगले 48 घंटे मौसम साफ रहने का अनुमान है, सिंचाई के लिए उपयुक्त समय है।
                """)

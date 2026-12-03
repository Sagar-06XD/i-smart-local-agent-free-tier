/* ==========================================================================
   AI SMART LOCAL AGENT — LocalAI FastAPI Client Service
   NOTE: No Gemini API keys are stored in frontend code. All chat requests go
   to the Python FastAPI endpoint POST /api/chat, which tries Gemini first and
   automatically falls back to the local bilingual NLP engine.
   ========================================================================== */

(function (global) {
  "use strict";

  const SUGGESTED_PROMPTS = {
    pothole: {
      en: "I want to report a pothole on a road in Bhopal.",
      hi: "मैं भोपाल की एक सड़क पर गड्ढे की शिकायत दर्ज करना चाहता हूँ।"
    },
    garbage: {
      en: "I want to report an overflowing garbage pile in my area.",
      hi: "मैं अपने क्षेत्र में कचरे के ढेर की शिकायत दर्ज करना चाहता हूँ।"
    },
    water: {
      en: "There is a water leakage issue near my street in Bhopal.",
      hi: "भोपाल में मेरी गली के पास पानी के रिसाव की समस्या है।"
    },
    track: {
      en: "How can I track my civic complaint?",
      hi: "मैं अपनी नागरिक शिकायत की स्थिति कैसे ट्रैक कर सकता हूँ?"
    }
  };

  class LocalAIRequestError extends Error {
    constructor(userMessage) {
      super(userMessage);
      this.name = "LocalAIRequestError";
      this.userMessage = userMessage;
    }
  }

  function friendlyErrorMessage(error, lang) {
    const isHi = lang === "hi";
    const status = error && error.status ? error.status : 0;

    if (status === 0) {
      return isHi
        ? "LocalAI बैकएंड से कनेक्ट नहीं हो सका। कृपया FastAPI सर्वर चालू करें और पुनः प्रयास करें।"
        : "Unable to reach the LocalAI backend. Please start the FastAPI server and try again.";
    }
    if (status === 422) {
      return isHi
        ? "संदेश बहुत लंबा है या प्रारूप गलत है। कृपया छोटा संदेश भेजें।"
        : "The message was too long or malformed. Please send a shorter message.";
    }
    if (status >= 500) {
      return isHi
        ? "LocalAI सेवा में अस्थायी समस्या है। कृपया थोड़ी देर बाद पुनः प्रयास करें।"
        : "LocalAI is temporarily unavailable. Please try again in a moment.";
    }
    return isHi
      ? "प्रतिक्रिया प्राप्त नहीं हो सकी। कृपया पुनः प्रयास करें।"
      : "Could not get a response. Please try again.";
  }

  async function sendMessage({ message, lang, history }) {
    const activeLang = lang === "hi" ? "hi" : "en";

    if (!global.SmartAPI) {
      throw new LocalAIRequestError(
        activeLang === "hi"
          ? "API क्लायंट लोड नहीं हो सका। पेज रीफ़्रेश करें।"
          : "The API client did not load. Please refresh the page."
      );
    }

    let data;
    try {
      data = await global.SmartAPI.post(
        "/api/chat",
        {
          message: message,
          lang: activeLang,
          history: Array.isArray(history) ? history : []
        },
        { auth: false }
      );
    } catch (err) {
      throw new LocalAIRequestError(friendlyErrorMessage(err, activeLang));
    }

    const reply = (data && data.reply) || "";
    if (!reply) {
      throw new LocalAIRequestError(
        activeLang === "hi"
          ? "LocalAI ने खाली उत्तर दिया। कृपया पुनः प्रयास करें।"
          : "LocalAI returned an empty response. Please try again."
      );
    }

    const isLocal = data && data.source === "local";
    const sourceTag = activeLang === "hi"
      ? (isLocal ? "Gemini उपलब्ध नहीं · लोकल NLP मदद कर रहा है" : "Gemini AI")
      : (isLocal ? "Gemini unavailable · Local NLP is helping" : "Gemini AI");
    const tags = [sourceTag];
    if (data && data.category) {
      tags.push((activeLang === "hi" ? "श्रेणी: " : "Category: ") + data.category);
    }
    if (data && data.model && !isLocal) tags.push(String(data.model));

    return {
      text: reply,
      tags: tags,
      actions: Array.isArray(data && data.actions) ? data.actions : [],
      source: isLocal ? "local" : "gemini",
      category: data && data.category ? data.category : null
    };
  }

  function getSuggestedPromptText(key, lang) {
    const entry = SUGGESTED_PROMPTS[key];
    if (!entry) return "";
    return entry[lang === "hi" ? "hi" : "en"] || entry.en;
  }

  global.LocalAIService = {
    resolveChatEndpoint: function () {
      /* Follows the shared runtime config (same-origin in production). */
      return (global.SmartAPI && global.SmartAPI.baseUrl ? global.SmartAPI.baseUrl : "") + "/api/chat";
    },
    sendMessage,
    getSuggestedPromptText,
    LocalAIRequestError
  };
})(window);

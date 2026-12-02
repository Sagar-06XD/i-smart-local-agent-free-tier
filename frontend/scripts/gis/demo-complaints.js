/* ==========================================================================
   AI SMART LOCAL AGENT — Demonstration GIS Complaint Dataset (Bhopal)
   NOTE: Clearly labelled sample data for frontend UI demonstration only.
   ========================================================================== */

(function (global) {
  "use strict";

  const BHOPAL_CENTER = {
    lat: 23.2599,
    lng: 77.4126,
    zoom: 13
  };

  const CATEGORY_META = {
    potholes: {
      en: "Potholes",
      hi: "गड्ढे (Potholes)"
    },
    garbage: {
      en: "Garbage",
      hi: "कचरा (Garbage)"
    },
    water_leakage: {
      en: "Water leakage",
      hi: "पानी रिसाव (Water leakage)"
    },
    drainage: {
      en: "Drainage",
      hi: "जल निकासी (Drainage)"
    },
    broken_streetlights: {
      en: "Broken streetlights",
      hi: "खराब स्ट्रीटलाइट (Broken streetlights)"
    },
    other_civic: {
      en: "Other civic issues",
      hi: "अन्य नागरिक समस्याएँ"
    }
  };

  const STATUS_META = {
    reported: {
      en: "Reported",
      hi: "दर्ज"
    },
    in_progress: {
      en: "In Progress",
      hi: "प्रगति में"
    },
    resolved: {
      en: "Resolved",
      hi: "समाधान पूर्ण"
    }
  };

  const DEMO_COMPLAINTS = [
    {
      id: "DEMO-BPL-101",
      category: "potholes",
      status: "reported",
      date: "2026-11-24",
      lat: 23.2332,
      lng: 77.4343,
      description: {
        en: "Sample: Deep pothole cluster near MP Nagar Zone-I main crossing slowing traffic.",
        hi: "डेमो: एमपी नगर ज़ोन-1 मुख्य चौराहे के पास सड़क पर गहरे गड्ढों की समस्या।"
      }
    },
    {
      id: "DEMO-BPL-102",
      category: "broken_streetlights",
      status: "in_progress",
      date: "2026-11-23",
      lat: 23.2512,
      lng: 77.4021,
      description: {
        en: "Sample: Four LED streetlights flickering along VIP Road lakeside stretch.",
        hi: "डेमो: वीआईपी रोड झील किनारे की सड़क पर 4 स्ट्रीटलाइट बंद या झिलमिला रही हैं।"
      }
    },
    {
      id: "DEMO-BPL-103",
      category: "water_leakage",
      status: "reported",
      date: "2026-11-25",
      lat: 23.2167,
      lng: 77.4348,
      description: {
        en: "Sample: Continuous clean-water pipeline seepage near Arera Colony E-4 corner.",
        hi: "डेमो: अरेरा कॉलोनी E-4 कोने के पास पानी की मुख्य पाइपलाइन से लगातार रिसाव।"
      }
    },
    {
      id: "DEMO-BPL-104",
      category: "garbage",
      status: "resolved",
      date: "2026-11-20",
      lat: 23.2468,
      lng: 77.4195,
      description: {
        en: "Sample: Overflowing roadside collection bin cleared near New Market gate.",
        hi: "डेमो: न्यू मार्केट गेट के पास भरा हुआ कचरा डिब्बा साफ़ कर दिया गया है।"
      }
    },
    {
      id: "DEMO-BPL-105",
      category: "drainage",
      status: "in_progress",
      date: "2026-11-22",
      lat: 23.2689,
      lng: 77.4074,
      description: {
        en: "Sample: Blocked stormwater drain causing waterlogging near Hamidia Road.",
        hi: "डेमो: हमीदिया रोड के पास नाली जाम होने से सड़क पर जलभराव की स्थिति।"
      }
    },
    {
      id: "DEMO-BPL-106",
      category: "potholes",
      status: "in_progress",
      date: "2026-11-21",
      lat: 23.2075,
      lng: 77.4175,
      description: {
        en: "Sample: Uneven road patch and surface wear near Shahpura Lake avenue.",
        hi: "डेमो: शाहपुरा झील मार्ग के पास सड़क की सतह उखड़ने से गड्ढा बन गया है।"
      }
    },
    {
      id: "DEMO-BPL-107",
      category: "garbage",
      status: "reported",
      date: "2026-11-26",
      lat: 23.2741,
      lng: 77.4312,
      description: {
        en: "Sample: Uncollected solid waste pile beside Ashoka Garden transit stop.",
        hi: "डेमो: अशोका गार्डन स्टॉप के पास कचरे का ढेर जमा होने की शिकायत।"
      }
    },
    {
      id: "DEMO-BPL-108",
      category: "broken_streetlights",
      status: "resolved",
      date: "2026-11-19",
      lat: 23.2295,
      lng: 77.3988,
      description: {
        en: "Sample: Streetlight pole relay repaired near TT Nagar Stadium approach.",
        hi: "डेमो: टीटी नगर स्टेडियम मार्ग पर खराब स्ट्रीटलाइट की मरम्मत पूर्ण।"
      }
    },
    {
      id: "DEMO-BPL-109",
      category: "water_leakage",
      status: "in_progress",
      date: "2026-11-24",
      lat: 23.2574,
      lng: 77.4562,
      description: {
        en: "Sample: Valve joint leakage reported near Govindpura industrial sector road.",
        hi: "डेमो: गोविंदपुरा औद्योगिक क्षेत्र सड़क के पास वॉल्व से पानी का रिसाव।"
      }
    },
    {
      id: "DEMO-BPL-110",
      category: "drainage",
      status: "reported",
      date: "2026-11-27",
      lat: 23.1846,
      lng: 77.4564,
      description: {
        en: "Sample: Open culvert silt buildup requiring desilting near Bagsewania.",
        hi: "डेमो: बागसेवनिया के पास नाले में गाद जमा होने से जल निकासी बाधित।"
      }
    }
  ];

  global.SmartLocalDemoGIS = {
    BHOPAL_CENTER,
    CATEGORY_META,
    STATUS_META,
    DEMO_COMPLAINTS
  };
})(window);

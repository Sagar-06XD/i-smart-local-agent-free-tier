/* ==========================================================================
   AI SMART LOCAL AGENT — Bilingual Localization Engine (English & Hindi)
   ========================================================================== */

(function (global) {
  "use strict";

  const STORAGE_KEY = "ai_smart_local_agent_lang";

  const TRANSLATIONS = {
    en: {
      skip_link: "Skip to main content",
      brand_sub: "Civic Intelligence",
      nav_home: "Home",
      nav_map: "Explore Map",
      nav_report: "Report Issue",
      nav_about: "About",
      nav_login: "Login",

      hero_eyebrow: "AI-Powered Urban Intelligence",
      hero_title_line1: "Smarter Cities.",
      hero_title_line2: "Better Communities.",
      hero_desc:
        "Report potholes, broken streetlights, water leaks, and sanitation issues in seconds. Our AI categorizes your complaint, pins the exact GPS location, and tracks resolution in real time.",
      hero_cta_report: "Report an Issue",
      hero_cta_map: "Explore Live Map",
      hero_localai_intro_prefix: "Meet LocalAI —",
      hero_localai_intro_body:
        "Your bilingual English & Hindi civic assistant that understands natural descriptions and checks for nearby duplicate reports automatically.",
      hero_localai_link: "Preview LocalAI",

      visual_header_title: "SMART CITY GIS · DEMO GRID",
      visual_header_pill: "Interactive Preview",
      visual_hint_left: "Hover or click a glowing marker to inspect sample civic telemetry",
      visual_hint_right: "Demo coordinates",

      insights_eyebrow: "Civic Pulse",
      insights_title: "City Insights at a Glance",
      insights_subtitle:
        "Clear visibility into neighborhood issues and municipal resolution progress.",
      insights_demo_badge: "Demonstration Data · Sample Preview",
      insight_reported_label: "Reported Issues",
      insight_reported_note: "Sample civic submissions across demo wards",
      insight_resolved_label: "Resolved Issues",
      insight_resolved_note: "Sample issues marked completed in demo data",
      insight_active_label: "Active Reports",
      insight_active_note: "Sample open cases currently under review",
      insight_demo_tag: "DEMO DATA",

      features_eyebrow: "Platform Capabilities",
      features_title: "Built for Fast, Transparent Civic Action",
      features_subtitle:
        "Every tool is designed so citizens can report issues in two clicks and municipalities can respond with precision.",

      feat1_title: "AI-Powered Complaint Reporting",
      feat1_desc:
        "Describe an issue in plain English or Hindi and attach a photo. AI automatically identifies the category, urgency, and department.",
      feat1_pill1: "Photo + GPS",
      feat1_pill2: "Auto-Categorized",

      feat2_title: "Interactive GIS Mapping",
      feat2_desc:
        "Visualize neighborhood complaints on an interactive OpenStreetMap & Leaflet view with filterable categories and hotspot awareness.",
      feat2_pill1: "OpenStreetMap",
      feat2_pill2: "Leaflet GIS",

      feat3_title: "Smart Issue Detection",
      feat3_desc:
        "Semantic NLP similarity powered by Sentence Transformers detects duplicate reports nearby so teams focus on fixing root problems faster.",
      feat3_pill1: "NLP Engine",
      feat3_pill2: "Duplicate Check",

      feat4_title: "Real-Time Complaint Tracking",
      feat4_desc:
        "Follow every report from submission to inspection and resolution through a clean citizen timeline and status notifications.",
      feat4_pill1: "Status Timeline",
      feat4_pill2: "Citizen Dashboard",

      localai_eyebrow: "Bilingual Assistant",
      localai_title: "Meet LocalAI — Civic Help in English & हिंदी",
      localai_subtitle:
        "No complicated municipal forms. Chat naturally in English or Hindi—LocalAI extracts the issue type, detects similar complaints, and prepares your report.",
      localai_pt1: "Understands conversational English and Hindi effortlessly.",
      localai_pt2: "Auto-classifies road, water, power, and sanitation complaints.",
      localai_pt3: "Checks nearby similar issues and tracks existing complaint IDs.",
      localai_cta: "Ask LocalAI",

      chat_live_pill: "LOCAL AI PREVIEW",
      chat_status: "Bilingual Preview · EN / हिंदी",
      chat_tab_en: "English Example",
      chat_tab_hi: "हिंदी उदाहरण",
      chat_footer_note: "Interactive preview · Bilingual NLP & similarity demo",
      chat_footer_launch: "Open Workspace →",

      cta_eyebrow: "Join the Smart Civic Movement",
      cta_title: "Your City. Your Voice. Your Impact.",
      cta_subtitle:
        "Spot an issue in your neighborhood? Report it in under a minute and help build cleaner, safer, smarter streets.",
      cta_button: "Report an Issue",

      floating_localai: "LocalAI",
      footer_tagline: "AI-Powered Civic Issue Reporting & Smart City Platform (College Minor Project).",
      footer_map: "Explore Map",
      footer_report: "Report Issue",
      footer_localai: "LocalAI Chat",
      footer_login: "Login",

      /* Placeholder Pages */
      back_home: "Back to Home",
      ph_badge: "Module Placeholder · Next Phase",
      ph_map_title: "Explore Live GIS Map",
      ph_map_desc:
        "The interactive OpenStreetMap & Leaflet GIS view with live complaint pins, filters, and GPS centering will be built here next.",
      ph_report_title: "Smart Complaint Reporting",
      ph_report_desc:
        "The photo-upload, GPS auto-detection, and AI-assisted civic issue reporting workflow will be implemented on this page.",
      ph_localai_title: "LocalAI Bilingual Assistant",
      ph_localai_desc:
        "The full-page English & Hindi LocalAI conversational assistant powered by Gemini API and Sentence Transformers will live here.",
      ph_login_title: "Secure Citizen & Admin Login",
      ph_login_desc:
        "JWT-secured citizen and municipal admin authentication will be integrated here in the authentication phase.",

      /* Interactive GIS Map Page */
      map_panel_eyebrow: "GIS Command View",
      map_panel_title: "Bhopal Civic Map",
      map_demo_notice: "Demonstration Data · Sample civic markers for UI preview",
      map_search_label: "Explore another city",
      map_search_placeholder: "Search city (e.g. Indore, Delhi, Mumbai)",
      map_search_btn: "Go",
      map_category_label: "Issue Category",
      map_status_label: "Complaint Status",
      map_cat_all: "All Categories",
      map_cat_potholes: "Potholes",
      map_cat_garbage: "Garbage",
      map_cat_water_leakage: "Water leakage",
      map_cat_drainage: "Drainage",
      map_cat_broken_streetlights: "Broken streetlights",
      map_cat_other_civic: "Other civic issues",
      municipal_status_label: "Municipal link",
      municipal_status_loading: "Municipal link: checking…",
      municipal_status_local: "Municipal link: Local only",
      municipal_status_awaiting: "Municipal link: Awaiting authorization",
      municipal_status_connected: "Municipal link: Connected",
      municipal_status_unknown: "Municipal link: unavailable",
      map_status_all: "All Statuses",
      map_status_reported: "Reported",
      map_status_in_progress: "In Progress",
      map_status_resolved: "Resolved",
      map_reset_filters: "Reset Filters",
      map_locate_btn: "My Location",
      map_reset_bhopal: "Bhopal",
      map_filters_toggle: "Filters & Search",
      map_click_hint: "Click anywhere on the map to pin a complaint location",
      map_selected_title: "Selected Complaint Location",
      map_selected_report: "Report Here",
      map_selected_clear: "Clear",

      /* LocalAI Chatbot Page */
      localai_page_eyebrow: "Bilingual Civic Assistant",
      localai_page_title: "LocalAI Assistant",
      localai_page_subtitle: "Describe any civic issue in English or Hindi, or check a sample complaint ID.",
      localai_demo_badge: "GEMINI OPTIONAL · LOCAL NLP",
      localai_demo_notice: "Gemini is used when configured; otherwise LocalAI replies with its built-in bilingual NLP fallback.",
      localai_prompts_label: "Suggested Prompts",
      localai_prompt_pothole: "Report a pothole",
      localai_prompt_garbage: "Report garbage",
      localai_prompt_water: "Water leakage",
      localai_prompt_track: "Track my complaint",
      localai_clear_chat: "Clear Chat",
      localai_back_home: "Back to Home",
      localai_status_ready: "Bilingual · EN / हिंदी",
      localai_input_placeholder: "Ask LocalAI in English or हिंदी... (Press Enter to send)",
      localai_send_btn: "Send",
      localai_quick_map: "Explore GIS Map",
      localai_quick_report: "Open Report Form",

      /* Citizen Dashboard */
      nav_dashboard: "Dashboard",
      dash_eyebrow: "Citizen Command Center",
      dash_welcome_prefix: "Welcome back,",
      dash_subtitle: "Monitor your civic reports, track municipal progress, and manage your citizen profile.",
      dash_demo_badge: "DEMO DATA",
      dash_demo_notice: "Sample citizen complaints and profile shown for demonstration only. Sign in to load your live complaints from the FastAPI backend.",
      dash_tab_overview: "Overview",
      dash_tab_complaints: "My Complaints",
      dash_tab_tracking: "Complaint Tracking",
      dash_tab_profile: "My Profile",
      dash_qa_report: "Report a New Issue",
      dash_qa_map: "Explore GIS Map",
      dash_qa_localai: "Open LocalAI Assistant",
      dash_stat_total: "Total Submitted",
      dash_stat_pending: "Pending",
      dash_stat_progress: "In Progress",
      dash_stat_resolved: "Resolved",
      dash_chart_cat_title: "Complaints by Category",
      dash_chart_cat_sub: "Distribution across demo Bhopal reports",
      dash_chart_rate_title: "Resolution Progress",
      dash_chart_rate_sub: "Completion ratio of sample submissions",
      dash_chart_resolved_label: "Resolved",
      dash_complaints_title: "My Submitted Complaints",
      dash_search_placeholder: "Search by ID, issue, or Bhopal location...",
      dash_filter_all_cats: "All Categories",
      dash_filter_all_status: "All Statuses",
      dash_status_submitted: "Submitted",
      dash_status_under_review: "Under review",
      dash_status_verified: "Verified",
      dash_status_in_progress: "In Progress",
      dash_status_resolved: "Resolved",
      dash_status_rejected: "Rejected",
      dash_col_id: "Tracking ID",
      dash_col_category: "Category",
      dash_col_date: "Date",
      dash_col_location: "Location",
      dash_col_status: "Status",
      dash_col_action: "Details",
      dash_view_btn: "Track",
      dash_no_results: "No matching demonstration complaints found.",
      dash_tracking_title: "Live Complaint Tracking Timeline",
      dash_tracking_select: "Select Complaint:",
      dash_stage_submitted: "Submitted",
      dash_stage_verified: "Verified",
      dash_stage_progress: "In Progress",
      dash_stage_resolved: "Resolved",
      dash_updates_title: "Status Updates",
      dash_profile_title: "My Citizen Profile",
      dash_profile_sub: "Changes are saved locally in your browser for this demo preview.",
      dash_field_name: "Full Name",
      dash_field_email: "Email Address",
      dash_field_phone: "Phone Number",
      dash_field_ward: "City & Ward",
      dash_btn_edit: "Edit Profile",
      dash_btn_save: "Save Changes",
      dash_btn_cancel: "Cancel",
      dash_settings_title: "Account Settings",
      dash_setting_email: "Email status notifications",
      dash_setting_sms: "SMS resolution alerts",
      dash_setting_ai: "LocalAI bilingual auto-assist",
      dash_detail_close: "Close",

      /* Shared navigation / auth */
      nav_admin: "Admin Center",
      nav_logout: "Logout",
      nav_register: "Register",
      auth_badge: "SECURE JWT ACCESS",
      auth_login_title: "Welcome back",
      auth_login_sub: "Sign in to report issues, track complaints and manage your civic profile.",
      auth_register_title: "Create your citizen account",
      auth_register_sub: "One account to report issues, follow their progress and talk to LocalAI.",
      auth_register_subtitle: "Join the platform to submit complaints and receive real-time civic updates.",
      auth_field_email: "Email address",
      auth_field_password: "Password",
      auth_field_confirm: "Confirm password",
      auth_field_name: "Full name",
      auth_field_phone: "Phone number (optional)",
      auth_field_city: "City",
      auth_field_ward: "Ward / locality (optional)",
      auth_btn_login: "Sign in",
      auth_btn_register: "Create account",
      auth_no_account: "New to the platform?",
      auth_have_account: "Already have an account?",
      auth_switch_register: "Create an account",
      auth_switch_login: "Sign in instead",
      auth_demo_hint: "Demo: register a new citizen account or use the admin account created by your administrator.",
      auth_next_hint: "You will be returned to the page you were viewing after sign in.",
      auth_logging_in: "Signing in...",
      auth_creating: "Creating account...",
      auth_guest: "Continue as guest",
      auth_guest_desc: "You can explore the map and chat with LocalAI without signing in.",
      auth_roles_title: "Two workspaces, one city",
      auth_role_citizen: "Citizen — report and track issues",
      auth_role_admin: "Admin — verify, prioritise and resolve",
      auth_password_rule: "Use at least 8 characters.",
      auth_error_mismatch: "Passwords do not match.",
      auth_error_email: "Enter a valid email address.",
      auth_error_name: "Please enter your full name.",
      auth_error_password_required: "Please enter your password.",
      auth_show_password: "Show",
      auth_hide_password: "Hide",
      auth_login_subtitle: "Sign in to report issues, track progress and manage city workflows.",
      auth_already_signed_in: "You are already signed in as",
      auth_switch_account: "Use another account",

      /* Issue reporting */
      report_badge: "CIVIC REPORT",
      report_title: "Report an issue in seconds",
      report_subtitle: "Describe the problem, pin its location and add a photo. Your report gets a unique tracking ID instantly.",
      report_sec_details: "1 · Issue details",
      report_sec_location: "2 · Pin the location",
      report_sec_media: "3 · Photo evidence (optional)",
      report_field_title: "Short title",
      report_field_desc: "Description",
      report_field_cat: "Issue category",
      report_field_address: "Landmark / address",
      report_field_city: "City",
      report_field_lat: "Latitude",
      report_field_lng: "Longitude",
      report_btn_use_gps: "Use my GPS location",
      report_btn_pick_map: "Pick on map",
      report_map_hint: "Click the map to drop a pin, or use your device GPS. Default: Bhopal, Madhya Pradesh.",
      report_btn_ai: "Let LocalAI classify this",
      report_btn_submit: "Submit complaint",
      report_btn_clear: "Clear form",
      report_submitting: "Submitting...",
      report_ai_hint: "LocalAI suggests a category and confidence from your description.",
      report_ai_result: "Suggested category",
      report_image_hint: "JPG, PNG or WEBP · up to 5 MB each · up to 4 images",
      report_success_title: "Complaint registered",
      report_success_desc: "Save this tracking ID to follow your report's progress.",
      report_success_id: "Tracking ID",
      report_success_view: "View my dashboard",
      report_success_map: "View on map",
      report_error: "Could not submit the complaint. Please check the details and try again.",
      report_login_required: "Sign in to submit a complaint and track it in your dashboard.",
      report_guest_notice: "You are browsing as a guest. Sign in to link this report to your account.",
      report_char_count: "characters",
      report_optional: "Optional",
      report_autofill_category: "Category detected",
      report_submit_success_note: "Your report is now visible on the city map.",
      report_add_photos: "Add photos",
      report_remove_photo: "Remove photo",
      report_photo_count: "photos selected",

      /* Admin command center */
      admin_badge: "MUNICIPAL OPERATIONS",
      admin_title: "Admin Command Center",
      admin_subtitle: "Verify citizen reports, set priorities and monitor resolution across the city.",
      admin_stat_total: "Total complaints",
      admin_stat_pending: "Awaiting verification",
      admin_stat_progress: "In progress",
      admin_stat_resolved: "Resolved",
      admin_tab_queue: "Complaint queue",
      admin_tab_analytics: "Analytics",
      admin_tab_map: "Map monitor",
      admin_queue_title: "Complaint management",
      admin_search_placeholder: "Search ID, title, citizen or location...",
      admin_col_id: "Tracking ID",
      admin_col_title: "Issue",
      admin_col_cat: "Category",
      admin_col_reporter: "Citizen",
      admin_col_status: "Status",
      admin_col_priority: "Priority",
      admin_col_actions: "Actions",
      admin_btn_verify: "Verify",
      admin_btn_resolve: "Resolve",
      admin_btn_progress: "Start work",
      admin_priority_label: "Set priority",
      admin_status_label: "Update status",
      admin_note_label: "Note for timeline",
      admin_note_placeholder: "Optional note for the citizen timeline",
      admin_btn_apply: "Apply update",
      admin_no_results: "No complaints match these filters.",
      admin_map_title: "Live complaint monitor",
      admin_analytics_title: "City analytics",
      admin_cat_chart: "Complaints by category",
      admin_city_stats: "By city",
      admin_demo_note: "Synthetic demo reports are labelled DEMO and never contain real citizen data.",
      admin_loading: "Loading complaints...",
      admin_error: "Unable to load admin data. Check that the backend is running.",
      admin_updated: "Complaint updated successfully.",
      admin_priority_low: "Low",
      admin_priority_medium: "Medium",
      admin_priority_high: "High",
      admin_priority_urgent: "Urgent",
      admin_status_submitted: "Submitted",
      admin_status_under_review: "Under review",
      admin_status_verified: "Verified",
      admin_status_in_progress: "In progress",
      admin_status_resolved: "Resolved",
      admin_status_rejected: "Rejected",
      admin_open_details: "Details",
      admin_close_details: "Close",
      admin_export_hint: "Filters apply to all admin views.",
      admin_empty_store: "No complaints yet. Submit a report from the citizen form.",

      /* Dashboard live mode */
      dash_live_badge: "LIVE DATA",
      dash_live_notice: "Showing complaints linked to your signed-in account.",
      dash_guest_notice: "You are viewing a sample dashboard. Sign in to see your own complaints.",
      dash_track_id_label: "Track by tracking ID",
      dash_track_placeholder: "e.g. BPL-20261129-AB12CD",
      dash_track_btn: "Track",
      dash_track_result: "Tracking result",
      dash_no_data: "No complaints submitted yet.",
      dash_error: "Could not load complaints from the backend.",

      /* Shared UI */
      common_loading: "Loading...",
      common_retry: "Retry",
      common_yes: "Yes",
      common_no: "No",
      common_save: "Save",
      common_cancel: "Cancel",
      common_required: "Required",
      common_demo_badge: "DEMO DATA",
      common_live_badge: "LIVE DATA",
      common_all: "All",
      common_distance: "Nearby",
      common_priority: "Priority",
      common_back: "Back",
      common_view_details: "View details",
      map_live_notice: "Live citizen reports from the FastAPI backend are shown together with labelled demo markers.",
      map_details_priority: "Priority",
      map_details_reporter: "Reported by",
      map_real_count: "live reports",
      map_demo_count: "demo markers"
    },

    hi: {
      skip_link: "मुख्य सामग्री पर जाएँ",
      brand_sub: "स्मार्ट नागरिक सेवा",
      nav_home: "होम",
      nav_map: "मैप देखें",
      nav_report: "शिकायत दर्ज करें",
      nav_about: "हमारे बारे में",
      nav_login: "लॉगिन",

      hero_eyebrow: "AI-संचालित स्मार्ट सिटी प्लेटफ़ॉर्म",
      hero_title_line1: "स्मार्ट शहर।",
      hero_title_line2: "बेहतर समुदाय।",
      hero_desc:
        "गड्ढे, खराब स्ट्रीटलाइट, पानी रिसाव और सफाई से जुड़ी समस्याएँ सेकंडों में दर्ज करें। हमारा AI आपकी शिकायत की श्रेणी पहचानता है, सटीक GPS लोकेशन पिन करता है और समाधान को ट्रैक करता है।",
      hero_cta_report: "शिकायत दर्ज करें",
      hero_cta_map: "लाइव मैप देखें",
      hero_localai_intro_prefix: "मिलिए LocalAI से —",
      hero_localai_intro_body:
        "आपका द्विभाषी (अंग्रेज़ी और हिंदी) AI सहायक, जो सामान्य भाषा समझता है और आस-पास की समान शिकायतों की स्वतः जाँच करता है।",
      hero_localai_link: "LocalAI झलक देखें",

      visual_header_title: "स्मार्ट सिटी GIS · डेमो ग्रिड",
      visual_header_pill: "इंटरैक्टिव झलक",
      visual_hint_left: "नमूना नागरिक डेटा देखने के लिए मार्कर पर होवर या क्लिक करें",
      visual_hint_right: "डेमो निर्देशांक",

      insights_eyebrow: "शहर की स्थिति",
      insights_title: "सिटी इनसाइट्स एक नज़र में",
      insights_subtitle:
        "स्थानीय समस्याओं और नगर निगम समाधान प्रगति की स्पष्ट जानकारी।",
      insights_demo_badge: "प्रदर्शन डेटा · डेमो झलक",
      insight_reported_label: "दर्ज शिकायतें",
      insight_reported_note: "डेमो वार्डों में प्राप्त नमूना शिकायतें",
      insight_resolved_label: "हल की गई शिकायतें",
      insight_resolved_note: "डेमो डेटा में पूर्ण चिह्नित समस्याएँ",
      insight_active_label: "सक्रिय शिकायतें",
      insight_active_note: "वर्तमान में समीक्षाधीन नमूना मामले",
      insight_demo_tag: "डेमो डेटा",

      features_eyebrow: "मुख्य क्षमताएँ",
      features_title: "तेज़ और पारदर्शी नागरिक कार्रवाई के लिए निर्मित",
      features_subtitle:
        "हर टूल को इतना सरल बनाया गया है कि नागरिक दो क्लिक में शिकायत दर्ज कर सकें और प्रशासन तुरंत कार्रवाई कर सके।",

      feat1_title: "AI-संचालित शिकायत दर्ज करना",
      feat1_desc:
        "हिंदी या अंग्रेज़ी में समस्या लिखें और फ़ोटो जोड़ें। AI स्वतः श्रेणी, प्राथमिकता और संबंधित विभाग की पहचान कर लेता है।",
      feat1_pill1: "फ़ोटो + GPS",
      feat1_pill2: "स्वतः वर्गीकरण",

      feat2_title: "इंटरैक्टिव GIS मैपिंग",
      feat2_desc:
        "OpenStreetMap और Leaflet पर आधारित इंटरैक्टिव मैप पर अपने क्षेत्र की समस्याएँ और हॉटस्पॉट स्पष्ट रूप से देखें।",
      feat2_pill1: "OpenStreetMap",
      feat2_pill2: "Leaflet GIS",

      feat3_title: "स्मार्ट समस्या पहचान",
      feat3_desc:
        "Sentence Transformers और NLP तकनीक आस-पास की समान या डुप्लिकेट शिकायतों की पहचान करती है ताकि समाधान तेज़ी से हो।",
      feat3_pill1: "NLP इंजन",
      feat3_pill2: "डुप्लिकेट जाँच",

      feat4_title: "रियल-टाइम शिकायत ट्रैकिंग",
      feat4_desc:
        "शिकायत दर्ज होने से लेकर निरीक्षण और समाधान तक हर चरण को सरल टाइमलाइन और स्टेटस अपडेट के साथ ट्रैक करें।",
      feat4_pill1: "स्टेटस टाइमलाइन",
      feat4_pill2: "नागरिक डैशबोर्ड",

      localai_eyebrow: "द्विभाषी सहायक",
      localai_title: "मिलिए LocalAI से — अंग्रेज़ी और हिंदी में सहायता",
      localai_subtitle:
        "जटिल फ़ॉर्म भरने की ज़रूरत नहीं। अंग्रेज़ी या हिंदी में सहज बातचीत करें—LocalAI समस्या की श्रेणी, स्थान और समान शिकायतों की पहचान करता है।",
      localai_pt1: "बोलचाल की हिंदी और अंग्रेज़ी दोनों को आसानी से समझता है।",
      localai_pt2: "सड़क, पानी, बिजली और स्वच्छता शिकायतों का स्वतः वर्गीकरण।",
      localai_pt3: "समान शिकायतों की जाँच और शिकायत ID से स्टेटस ट्रैकिंग।",
      localai_cta: "LocalAI से पूछें",

      chat_live_pill: "लोकल AI झलक",
      chat_status: "द्विभाषी झलक · EN / हिंदी",
      chat_tab_en: "अंग्रेज़ी उदाहरण",
      chat_tab_hi: "हिंदी उदाहरण",
      chat_footer_note: "इंटरैक्टिव झलक · द्विभाषी NLP एवं समानता डेमो",
      chat_footer_launch: "चैट खोलें →",

      cta_eyebrow: "स्मार्ट नागरिक पहल से जुड़ें",
      cta_title: "आपका शहर। आपकी आवाज़। आपका प्रभाव।",
      cta_subtitle:
        "अपने आस-पास कोई समस्या दिखी? एक मिनट से भी कम समय में रिपोर्ट करें और स्वच्छ, सुरक्षित व स्मार्ट शहर बनाने में मदद करें।",
      cta_button: "शिकायत दर्ज करें",

      floating_localai: "LocalAI",
      footer_tagline: "AI-संचालित नागरिक समस्या रिपोर्टिंग एवं स्मार्ट सिटी प्लेटफ़ॉर्म (कॉलेज माइनर प्रोजेक्ट)।",
      footer_map: "मैप देखें",
      footer_report: "शिकायत दर्ज करें",
      footer_localai: "LocalAI चैट",
      footer_login: "लॉगिन",

      /* Placeholder Pages */
      back_home: "होम पर लौटें",
      ph_badge: "मॉड्यूल प्लेसहोल्डर · अगला चरण",
      ph_map_title: "लाइव GIS मैप देखें",
      ph_map_desc:
        "OpenStreetMap और Leaflet आधारित लाइव शिकायत मैप, फ़िल्टर और GPS नियंत्रण अगले चरण में यहाँ जोड़े जाएंगे।",
      ph_report_title: "स्मार्ट शिकायत रिपोर्टिंग",
      ph_report_desc:
        "फ़ोटो अपलोड, GPS लोकेशन पहचान और AI-सहायता प्राप्त शिकायत दर्ज करने की प्रक्रिया यहाँ बनाई जाएगी।",
      ph_localai_title: "LocalAI द्विभाषी सहायक",
      ph_localai_desc:
        "Gemini API और Sentence Transformers से संचालित पूर्ण-पेज अंग्रेज़ी एवं हिंदी LocalAI चैटबॉट यहाँ उपलब्ध होगा।",
      ph_login_title: "सुरक्षित नागरिक एवं एडमिन लॉगिन",
      ph_login_desc:
        "JWT-सुरक्षित नागरिक और नगर निगम एडमिन लॉगिन व पंजीकरण प्रणाली अगले चरण में यहाँ जोड़ी जाएगी।",

      /* Interactive GIS Map Page */
      map_panel_eyebrow: "GIS कमांड व्यू",
      map_panel_title: "भोपाल नागरिक मैप",
      map_demo_notice: "डेमो डेटा · UI पूर्वावलोकन के लिए नमूना शिकायतें",
      map_search_label: "अन्य शहर खोजें",
      map_search_placeholder: "शहर खोजें (जैसे इंदौर, दिल्ली, मुंबई)",
      map_search_btn: "खोजें",
      map_category_label: "समस्या श्रेणी",
      map_status_label: "शिकायत स्थिति",
      map_cat_all: "सभी श्रेणियाँ",
      map_cat_potholes: "गड्ढे (Potholes)",
      map_cat_garbage: "कचरा (Garbage)",
      map_cat_water_leakage: "पानी रिसाव (Water leakage)",
      map_cat_drainage: "जल निकासी (Drainage)",
      map_cat_broken_streetlights: "खराब स्ट्रीटलाइट (Broken streetlights)",
      map_cat_other_civic: "अन्य नागरिक समस्याएँ",
      municipal_status_label: "नगरपालिका लिंक",
      municipal_status_loading: "नगरपालिका लिंक: जाँच हो रही है…",
      municipal_status_local: "नगरपालिका लिंक: केवल स्थानीय",
      municipal_status_awaiting: "नगरपालिका लिंक: अनुमोदन की प्रतीक्षा",
      municipal_status_connected: "नगरपालिका लिंक: जुड़ा हुआ",
      municipal_status_unknown: "नगरपालिका लिंक: उपलब्ध नहीं",
      map_status_all: "सभी स्थितियाँ",
      map_status_reported: "दर्ज",
      map_status_in_progress: "प्रगति में",
      map_status_resolved: "समाधान पूर्ण",
      map_reset_filters: "फ़िल्टर रीसेट करें",
      map_locate_btn: "मेरा स्थान",
      map_reset_bhopal: "भोपाल",
      map_filters_toggle: "फ़िल्टर और खोज",
      map_click_hint: "शिकायत स्थान चुनने के लिए मैप पर कहीं भी क्लिक करें",
      map_selected_title: "चयनित शिकायत स्थान",
      map_selected_report: "यहाँ रिपोर्ट करें",
      map_selected_clear: "हटाएँ",

      /* LocalAI Chatbot Page */
      localai_page_eyebrow: "द्विभाषी नागरिक सहायक",
      localai_page_title: "LocalAI सहायक",
      localai_page_subtitle: "अंग्रेज़ी या हिंदी में किसी भी नागरिक समस्या का वर्णन करें, या नमूना शिकायत ID जाँचें।",
      localai_demo_badge: "GEMINI वैकल्पिक · लोकल NLP",
      localai_demo_notice: "Gemini कॉन्फ़िगर होने पर उपयोग होता है; अन्यथा LocalAI अपने द्विभाषी NLP फ़ॉलबैक से जवाब देता है।",
      localai_prompts_label: "सुझाए गए प्रश्न",
      localai_prompt_pothole: "गड्ढे की शिकायत दर्ज करें",
      localai_prompt_garbage: "कचरा समस्या की रिपोर्ट करें",
      localai_prompt_water: "पानी के रिसाव की शिकायत",
      localai_prompt_track: "मेरी शिकायत ट्रैक करें",
      localai_clear_chat: "चैट साफ़ करें",
      localai_back_home: "होम पर लौटें",
      localai_status_ready: "द्विभाषी · EN / हिंदी",
      localai_input_placeholder: "LocalAI से अंग्रेज़ी या हिंदी में पूछें... (भेजने के लिए Enter दबाएँ)",
      localai_send_btn: "भेजें",
      localai_quick_map: "GIS मैप देखें",
      localai_quick_report: "रिपोर्ट फ़ॉर्म खोलें",

      /* Citizen Dashboard */
      nav_dashboard: "डैशबोर्ड",
      dash_eyebrow: "नागरिक कमांड सेंटर",
      dash_welcome_prefix: "वापसी पर स्वागत है,",
      dash_subtitle: "अपनी नागरिक शिकायतों की निगरानी करें, समाधान प्रगति ट्रैक करें और अपनी प्रोफ़ाइल प्रबंधित करें।",
      dash_demo_badge: "डेमो डेटा",
      dash_demo_notice: "केवल प्रदर्शन के लिए नमूना शिकायतें और प्रोफ़ाइल दिखाई गई हैं। अपनी लाइव शिकायतें FastAPI बैकएंड से लोड करने के लिए साइन इन करें।",
      dash_tab_overview: "सारांश",
      dash_tab_complaints: "मेरी शिकायतें",
      dash_tab_tracking: "शिकायत ट्रैकिंग",
      dash_tab_profile: "मेरी प्रोफ़ाइल",
      dash_qa_report: "नई शिकायत दर्ज करें",
      dash_qa_map: "GIS मैप देखें",
      dash_qa_localai: "LocalAI सहायक खोलें",
      dash_stat_total: "कुल शिकायतें",
      dash_stat_pending: "लंबित",
      dash_stat_progress: "प्रगति में",
      dash_stat_resolved: "समाधान पूर्ण",
      dash_chart_cat_title: "श्रेणी के अनुसार शिकायतें",
      dash_chart_cat_sub: "डेमो भोपाल रिपोर्ट का वितरण",
      dash_chart_rate_title: "समाधान प्रगति",
      dash_chart_rate_sub: "नमूना शिकायतों के समाधान का अनुपात",
      dash_chart_resolved_label: "समाधान",
      dash_complaints_title: "मेरी दर्ज शिकायतें",
      dash_search_placeholder: "ID, समस्या या भोपाल स्थान से खोजें...",
      dash_filter_all_cats: "सभी श्रेणियाँ",
      dash_filter_all_status: "सभी स्थितियाँ",
      dash_status_submitted: "दर्ज",
      dash_status_under_review: "समीक्षाधीन",
      dash_status_verified: "सत्यापित",
      dash_status_in_progress: "प्रगति में",
      dash_status_resolved: "समाधान पूर्ण",
      dash_status_rejected: "खारिज",
      dash_col_id: "ट्रैकिंग ID",
      dash_col_category: "श्रेणी",
      dash_col_date: "तिथि",
      dash_col_location: "स्थान",
      dash_col_status: "स्थिति",
      dash_col_action: "विवरण",
      dash_view_btn: "ट्रैक करें",
      dash_no_results: "कोई मेल खाने वाली डेमो शिकायत नहीं मिली।",
      dash_tracking_title: "शिकायत ट्रैकिंग टाइमलाइन",
      dash_tracking_select: "शिकायत चुनें:",
      dash_stage_submitted: "दर्ज",
      dash_stage_verified: "सत्यापित",
      dash_stage_progress: "प्रगति में",
      dash_stage_resolved: "समाधान पूर्ण",
      dash_updates_title: "स्थिति अपडेट",
      dash_profile_title: "मेरी नागरिक प्रोफ़ाइल",
      dash_profile_sub: "इस डेमो प्रीव्यू में बदलाव आपके ब्राउज़र में स्थानीय रूप से सहेजे जाते हैं।",
      dash_field_name: "पूरा नाम",
      dash_field_email: "ईमेल पता",
      dash_field_phone: "फ़ोन नंबर",
      dash_field_ward: "शहर एवं वार्ड",
      dash_btn_edit: "प्रोफ़ाइल संपादित करें",
      dash_btn_save: "बदलाव सहेजें",
      dash_btn_cancel: "रद करें",
      dash_settings_title: "खाता सेटिंग्स",
      dash_setting_email: "ईमेल स्थिति सूचनाएँ",
      dash_setting_sms: "SMS समाधान अलर्ट",
      dash_setting_ai: "LocalAI द्विभाषी स्वतः सहायता",
      dash_detail_close: "बंद करें",

      /* Shared navigation / auth */
      nav_admin: "एडमिन सेंटर",
      nav_logout: "लॉगआउट",
      nav_register: "पंजीकरण",
      auth_badge: "सुरक्षित JWT पहुँच",
      auth_login_title: "वापसी पर स्वागत है",
      auth_login_sub: "शिकायत दर्ज करने, स्थिति ट्रैक करने और नागरिक प्रोफ़ाइल प्रबंधित करने के लिए साइन इन करें।",
      auth_register_title: "नागरिक खाता बनाएँ",
      auth_register_sub: "शिकायत दर्ज करने, उनकी प्रगति देखने और LocalAI से बात करने के लिए एक खाता बनाएँ।",
      auth_register_subtitle: "शिकायतें दर्ज करने और वास्तविक समय की नागरिक अपडेट पाने के लिए प्लेटफ़ॉर्म से जुड़ें।",
      auth_field_email: "ईमेल पता",
      auth_field_password: "पासवर्ड",
      auth_field_confirm: "पासवर्ड की पुष्टि करें",
      auth_field_name: "पूरा नाम",
      auth_field_phone: "फ़ोन नंबर (वैकल्पिक)",
      auth_field_city: "शहर",
      auth_field_ward: "वार्ड / इलाका (वैकल्पिक)",
      auth_btn_login: "साइन इन",
      auth_btn_register: "खाता बनाएँ",
      auth_no_account: "प्लेटफ़ॉर्म पर नए हैं?",
      auth_have_account: "पहले से खाता है?",
      auth_switch_register: "खाता बनाएँ",
      auth_switch_login: "साइन इन करें",
      auth_demo_hint: "डेमो: नया नागरिक खाता पंजीकृत करें या प्रशासक द्वारा बनाया गया एडमिन खाता उपयोग करें।",
      auth_next_hint: "साइन इन के बाद आपको उसी पेज पर वापस भेज दिया जाएगा।",
      auth_logging_in: "साइन इन हो रहा है...",
      auth_creating: "खाता बनाया जा रहा है...",
      auth_guest: "अतिथि के रूप में जारी रखें",
      auth_guest_desc: "आप साइन इन के बिना मैप देख और LocalAI से चैट कर सकते हैं।",
      auth_roles_title: "दो कार्यक्षेत्र, एक शहर",
      auth_role_citizen: "नागरिक — शिकायत दर्ज करें और ट्रैक करें",
      auth_role_admin: "एडमिन — सत्यापन, प्राथमिकता और समाधान",
      auth_password_rule: "कम से कम 8 अक्षरों का पासवर्ड रखें।",
      auth_error_mismatch: "पासवर्ड मेल नहीं खाते।",
      auth_error_email: "मान्य ईमेल पता दर्ज करें।",
      auth_error_name: "कृपया अपना पूरा नाम दर्ज करें।",
      auth_error_password_required: "कृपया अपना पासवर्ड दर्ज करें।",
      auth_show_password: "दिखाएँ",
      auth_hide_password: "छिपाएँ",
      auth_login_subtitle: "शिकायत दर्ज करने, प्रगति ट्रैक करने और शहर के कार्यप्रवाह प्रबंधित करने के लिए साइन इन करें।",
      auth_already_signed_in: "आप पहले से इस रूप में साइन इन हैं",
      auth_switch_account: "दूसरा खाता उपयोग करें",

      /* Issue reporting */
      report_badge: "नागरिक शिकायत",
      report_title: "सेकंडों में समस्या दर्ज करें",
      report_subtitle: "समस्या का वर्णन करें, स्थान पिन करें और फ़ोटो जोड़ें। आपकी शिकायत को तुरंत एक विशिष्ट ट्रैकिंग ID मिलती है।",
      report_sec_details: "1 · समस्या का विवरण",
      report_sec_location: "2 · स्थान पिन करें",
      report_sec_media: "3 · फ़ोटो प्रमाण (वैकल्पिक)",
      report_field_title: "संक्षिप्त शीर्षक",
      report_field_desc: "विवरण",
      report_field_cat: "समस्या श्रेणी",
      report_field_address: "लैंडमार्क / पता",
      report_field_city: "शहर",
      report_field_lat: "अक्षांश (Latitude)",
      report_field_lng: "देशांतर (Longitude)",
      report_btn_use_gps: "मेरा GPS स्थान लगाएँ",
      report_btn_pick_map: "मैप पर चुनें",
      report_map_hint: "पिन गिराने के लिए मैप पर क्लिक करें या डिवाइस GPS उपयोग करें। डिफ़ॉल्ट: भोपाल, मध्य प्रदेश।",
      report_btn_ai: "LocalAI से श्रेणी पहचानें",
      report_btn_submit: "शिकायत दर्ज करें",
      report_btn_clear: "फ़ॉर्म साफ़ करें",
      report_submitting: "शिकायत दर्ज हो रही है...",
      report_ai_hint: "LocalAI आपके विवरण से श्रेणी और विश्वास सुझाता है।",
      report_ai_result: "सुझाई गई श्रेणी",
      report_image_hint: "JPG, PNG या WEBP · प्रत्येक अधिकतम 5 MB · अधिकतम 4 फ़ोटो",
      report_success_title: "शिकायत दर्ज हो गई",
      report_success_desc: "शिकायत की प्रगति देखने के लिए यह ट्रैकिंग ID सहेजें।",
      report_success_id: "ट्रैकिंग ID",
      report_success_view: "मेरा डैशबोर्ड देखें",
      report_success_map: "मैप पर देखें",
      report_error: "शिकायत दर्ज नहीं हो सकी। विवरण जाँचकर पुनः प्रयास करें।",
      report_login_required: "शिकायत दर्ज करने और डैशबोर्ड में ट्रैक करने के लिए साइन इन करें।",
      report_guest_notice: "आप अतिथि के रूप में देख रहे हैं। शिकायत को अपने खाते से जोड़ने के लिए साइन इन करें।",
      report_char_count: "अक्षर",
      report_optional: "वैकल्पिक",
      report_autofill_category: "श्रेणी पहचानी गई",
      report_submit_success_note: "आपकी शिकायत अब शहर के मैप पर दिख रही है।",
      report_add_photos: "फ़ोटो जोड़ें",
      report_remove_photo: "फ़ोटो हटाएँ",
      report_photo_count: "फ़ोटो चुनी गई",

      /* Admin command center */
      admin_badge: "नगर प्रशासन",
      admin_title: "एडमिन कमांड सेंटर",
      admin_subtitle: "नागरिक रिपोर्ट सत्यापित करें, प्राथमिकता तय करें और पूरे शहर में समाधान की निगरानी करें।",
      admin_stat_total: "कुल शिकायतें",
      admin_stat_pending: "सत्यापन प्रतीक्षारत",
      admin_stat_progress: "प्रगति में",
      admin_stat_resolved: "समाधान पूर्ण",
      admin_tab_queue: "शिकायत कतार",
      admin_tab_analytics: "विश्लेषण",
      admin_tab_map: "मैप निगरानी",
      admin_queue_title: "शिकायत प्रबंधन",
      admin_search_placeholder: "ID, शीर्षक, नागरिक या स्थान खोजें...",
      admin_col_id: "ट्रैकिंग ID",
      admin_col_title: "समस्या",
      admin_col_cat: "श्रेणी",
      admin_col_reporter: "नागरिक",
      admin_col_status: "स्थिति",
      admin_col_priority: "प्राथमिकता",
      admin_col_actions: "कार्रवाई",
      admin_btn_verify: "सत्यापित करें",
      admin_btn_resolve: "समाधान करें",
      admin_btn_progress: "कार्य शुरू करें",
      admin_priority_label: "प्राथमिकता सेट करें",
      admin_status_label: "स्थिति अपडेट करें",
      admin_note_label: "टाइमलाइन के लिए नोट",
      admin_note_placeholder: "नागरिक टाइमलाइन के लिए वैकल्पिक नोट",
      admin_btn_apply: "अपडेट लागू करें",
      admin_no_results: "इन फ़िल्टर से कोई शिकायत नहीं मिली।",
      admin_map_title: "लाइव शिकायत निगरानी",
      admin_analytics_title: "शहर विश्लेषण",
      admin_cat_chart: "श्रेणी अनुसार शिकायतें",
      admin_city_stats: "शहर अनुसार",
      admin_demo_note: "सिंथेटिक डेमो रिपोर्ट को DEMO चिह्नित किया गया है और उनमें वास्तविक नागरिक डेटा नहीं होता।",
      admin_loading: "शिकायतें लोड हो रही हैं...",
      admin_error: "एडमिन डेटा लोड नहीं हो सका। जाँचें कि बैकएंड चल रहा है।",
      admin_updated: "शिकायत सफलतापूर्वक अपडेट हुई।",
      admin_priority_low: "कम",
      admin_priority_medium: "मध्यम",
      admin_priority_high: "अधिक",
      admin_priority_urgent: "अत्यधिक",
      admin_status_submitted: "दर्ज",
      admin_status_under_review: "समीक्षाधीन",
      admin_status_verified: "सत्यापित",
      admin_status_in_progress: "प्रगति में",
      admin_status_resolved: "समाधान पूर्ण",
      admin_status_rejected: "खारिज",
      admin_open_details: "विवरण",
      admin_close_details: "बंद करें",
      admin_export_hint: "फ़िल्टर सभी एडमिन दृश्यों पर लागू होते हैं।",
      admin_empty_store: "अभी कोई शिकायत नहीं है। नागरिक फ़ॉर्म से रिपोर्ट दर्ज करें।",

      /* Dashboard live mode */
      dash_live_badge: "लाइव डेटा",
      dash_live_notice: "आपके साइन-इन खाते से जुड़ी शिकायतें दिख रही हैं।",
      dash_guest_notice: "आप नमूना डैशबोर्ड देख रहे हैं। अपनी शिकायतें देखने के लिए साइन इन करें।",
      dash_track_id_label: "ट्रैकिंग ID से ट्रैक करें",
      dash_track_placeholder: "जैसे BPL-20261129-AB12CD",
      dash_track_btn: "ट्रैक करें",
      dash_track_result: "ट्रैकिंग परिणाम",
      dash_no_data: "अभी कोई शिकायत दर्ज नहीं है।",
      dash_error: "बैकएंड से शिकायतें लोड नहीं हो सकीं।",

      /* Shared UI */
      common_loading: "लोड हो रहा है...",
      common_retry: "पुनः प्रयास",
      common_yes: "हाँ",
      common_no: "नहीं",
      common_save: "सहेजें",
      common_cancel: "रद करें",
      common_required: "आवश्यक",
      common_demo_badge: "डेमो डेटा",
      common_live_badge: "लाइव डेटा",
      common_all: "सभी",
      common_distance: "आस-पास",
      common_priority: "प्राथमिकता",
      common_back: "वापस",
      common_view_details: "विवरण देखें",
      map_live_notice: "FastAPI बैकएंड की लाइव शिकायतें और लेबल वाले डेमो मार्कर एक साथ दिखाए जाते हैं।",
      map_details_priority: "प्राथमिकता",
      map_details_reporter: "रिपोर्टकर्ता",
      map_real_count: "लाइव रिपोर्ट",
      map_demo_count: "डेमो मार्कर"
    }
  };

  function getLanguage() {
    try {
      const saved = global.localStorage.getItem(STORAGE_KEY);
      if (saved === "hi" || saved === "en") return saved;
    } catch (_) {
      /* Ignore storage restrictions */
    }
    return "en";
  }

  function t(key, lang) {
    const activeLang = lang || getLanguage();
    const dict = TRANSLATIONS[activeLang] || TRANSLATIONS.en;
    return dict[key] || TRANSLATIONS.en[key] || key;
  }

  function applyTranslations(lang) {
    const activeLang = lang === "hi" ? "hi" : "en";
    document.documentElement.lang = activeLang;

    const nodes = document.querySelectorAll("[data-i18n]");
    nodes.forEach((node) => {
      const key = node.getAttribute("data-i18n");
      if (key) {
        node.textContent = t(key, activeLang);
      }
    });

    const placeholderNodes = document.querySelectorAll("[data-i18n-placeholder]");
    placeholderNodes.forEach((node) => {
      const key = node.getAttribute("data-i18n-placeholder");
      if (key) {
        node.setAttribute("placeholder", t(key, activeLang));
      }
    });

    const ariaNodes = document.querySelectorAll("[data-i18n-aria-label]");
    ariaNodes.forEach((node) => {
      const key = node.getAttribute("data-i18n-aria-label");
      if (key) {
        node.setAttribute("aria-label", t(key, activeLang));
      }
    });

    const titleNodes = document.querySelectorAll("[data-i18n-title]");
    titleNodes.forEach((node) => {
      const key = node.getAttribute("data-i18n-title");
      if (key) {
        node.setAttribute("title", t(key, activeLang));
      }
    });

    const toggleButtons = document.querySelectorAll("[data-lang-option]");
    toggleButtons.forEach((btn) => {
      const isCurrent = btn.getAttribute("data-lang-option") === activeLang;
      btn.setAttribute("aria-pressed", String(isCurrent));
    });
  }

  function setLanguage(lang) {
    const nextLang = lang === "hi" ? "hi" : "en";
    try {
      global.localStorage.setItem(STORAGE_KEY, nextLang);
    } catch (_) {
      /* Ignore storage restrictions */
    }
    applyTranslations(nextLang);
    global.dispatchEvent(new CustomEvent("languageChanged", { detail: { lang: nextLang } }));
  }

  function init() {
    const current = getLanguage();
    applyTranslations(current);

    document.querySelectorAll("[data-lang-option]").forEach((btn) => {
      btn.addEventListener("click", () => {
        const chosen = btn.getAttribute("data-lang-option");
        setLanguage(chosen);
      });
    });
  }

  global.SmartLocalI18n = {
    init,
    getLanguage,
    setLanguage,
    applyTranslations,
    t
  };

  document.addEventListener("DOMContentLoaded", init);
})(window);

// Copy this file to secrets.h (same folder) and fill in your values.
// secrets.h is gitignored so your credentials never reach the repository.
#pragma once

const char *WIFI_SSID = "your-2.4GHz-network";
const char *WIFI_PASS = "your-wifi-password";

// Must match DEVICE_API_KEY in the backend's .env.
const char *DEVICE_KEY = "dev-device-key-change-me";

// Optional: built-in door cards (USER1, USER2). Leave them out to use only cards
// enrolled from the portal.
// #define BUILTIN_CARD_1_SIZE 4
// #define BUILTIN_CARD_1_UID {0x01, 0x23, 0x45, 0x67}
// #define BUILTIN_CARD_1_NAME "USER 1"   // shown on the LCD, up to 15 characters
// #define BUILTIN_CARD_2_SIZE 4
// #define BUILTIN_CARD_2_UID {0x89, 0xAB, 0xCD, 0xEF}
// #define BUILTIN_CARD_2_NAME "USER 2"

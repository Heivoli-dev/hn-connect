#pragma once
void hn_ui_init(void);
void hn_ui_draw(const char *ip, const char *code, int seconds, const char *status,
                int sd, int usb, const char *footer);
void hn_ui_present(void);

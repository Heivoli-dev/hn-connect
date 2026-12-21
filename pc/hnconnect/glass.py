"""Native desktop backdrop. Qt alpha is real; backdrop blur is owned by the OS."""
import sys


def enable_backdrop(widget) -> str:
    if sys.platform == 'darwin':
        try:
            import objc
            from AppKit import (NSVisualEffectView, NSVisualEffectMaterialUnderWindowBackground,
                                NSVisualEffectBlendingModeBehindWindow, NSVisualEffectStateActive,
                                NSColor, NSWindowBelow)
            if getattr(widget, '_native_glass', None) is not None:
                return 'Verre natif macOS'
            view = objc.objc_object(c_void_p=int(widget.winId()))
            window = view.window()
            content = window.contentView()
            parent = content.superview()
            if parent is None:
                return 'Transparence seule (conteneur natif indisponible)'
            window.setOpaque_(False)
            window.setBackgroundColor_(NSColor.clearColor())
            effect = NSVisualEffectView.alloc().initWithFrame_(content.frame())
            effect.setMaterial_(NSVisualEffectMaterialUnderWindowBackground)
            effect.setBlendingMode_(NSVisualEffectBlendingModeBehindWindow)
            effect.setState_(NSVisualEffectStateActive)
            effect.setAutoresizingMask_(18)  # NSViewWidthSizable | NSViewHeightSizable
            effect.setWantsLayer_(True)
            effect.layer().setCornerRadius_(24)
            effect.layer().setMasksToBounds_(True)
            # A subview of Qt's content view covers Qt's painted controls, even
            # when placed below its other subviews. Use a sibling BELOW Qt.
            parent.addSubview_positioned_relativeTo_(effect, NSWindowBelow, content)
            widget._native_glass = effect
            return 'Verre natif macOS'
        except (ImportError, AttributeError, ValueError, RuntimeError) as error:
            return f'Transparence seule : {error}'
    if sys.platform == 'win32':
        import ctypes
        from ctypes import wintypes
        try:
            hwnd = int(widget.winId())
            class Accent(ctypes.Structure):
                _fields_ = [('state', ctypes.c_int), ('flags', ctypes.c_int),
                            ('gradient', ctypes.c_uint), ('animation', ctypes.c_int)]
            class Composition(ctypes.Structure):
                _fields_ = [('attribute', ctypes.c_int), ('data', ctypes.c_void_p),
                            ('size', ctypes.c_size_t)]
            # Acrylic on Windows 10/11; Windows controls reduction/transparency settings.
            accent = Accent(4, 2, 0x40F4EBDD, 0)
            data = Composition(19, ctypes.addressof(accent), ctypes.sizeof(accent))
            user = ctypes.WinDLL('user32', use_last_error=True)
            user.SetWindowCompositionAttribute.argtypes = [wintypes.HWND, ctypes.POINTER(Composition)]
            user.SetWindowCompositionAttribute.restype = wintypes.BOOL
            if user.SetWindowCompositionAttribute(hwnd, ctypes.byref(data)):
                return 'Acrylic natif Windows'
        except (OSError, AttributeError):
            pass
        return 'Transparence seule (flou non disponible)'
    return 'Transparence du compositeur (flou selon le bureau Linux)'

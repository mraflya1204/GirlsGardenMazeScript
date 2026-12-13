import sys; sys.path[:0] = [".", "tests"]
import cv2, numpy as np, regression as r, rami.bot as b

# The shop is recognised while it is still fading in; a menu click during the fade is
# ignored by the game, so Type Gear never opens and the Physical tab can't be found.
daily = cv2.imread("reference/autofix_20261212-160131.png")
typegear = cv2.imread("reference/shop_typegear.png")
fade = [cv2.convertScaleAbs(daily, alpha=a) for a in (0.55, 0.75, 0.9)]

bot = r.OfflineBot(daily)
state = {"frames": list(fade), "shown": fade[0], "menu": False}


def look():
    if state["menu"]:
        img = typegear
    elif state["frames"]:
        img = state["frames"].pop(0)
    else:
        img = daily
    state["shown"] = img
    bot.last_img = img
    return img


def click(pt, screen, label):
    bot.actions.append(label)
    fading = any(state["shown"] is f for f in fade)
    if label == "menu type_gear" and not fading:
        state["menu"] = True


bot.look = look
bot.shop_look = look
bot.click = click
look()  # the frame on_shop was called with: still fading in

try:
    bot.open_menu("type_gear")
    bot.open_type_tab("Physical", *b.TYPE_TABS["Physical"])
except b.Stop as stop:
    print("STOP:", stop, bot.actions)
    sys.exit(1)
print("handled:", bot.actions)
sys.exit(0)

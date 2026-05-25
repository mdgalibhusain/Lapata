"""
🔥 LAPATA Bind Tool — Telegram Bot
Saari features inline buttons ke saath!
"""
import requests
import json
import time
import urllib.parse
import base64
import hashlib
import urllib3
import asyncio
from datetime import datetime
from Crypto.Cipher import AES
from Crypto.Util.Padding import pad, unpad
from telegram import Update, InlineKeyboardButton, InlineKeyboardMarkup, ReplyKeyboardMarkup, KeyboardButton
from telegram.ext import (
    ApplicationBuilder, CommandHandler, CallbackQueryHandler,
    MessageHandler, ContextTypes, ConversationHandler, filters
)

import MajoRLogin_pb2 as mLpB
import MajorLoginRes_pb2 as mLrPb

urllib3.disable_warnings(urllib3.exceptions.InsecureRequestWarning)

# ===================== CONFIG =====================
BOT_TOKEN = "8569171662:AAFaUzpYlLbq7T2d60mOnqvv_P65B-KtKi4"
ADMIN_ID  = 5545341929

AeSkEy = b'Yg&tc%DEuh6%Zc^8'
AeSiV  = b'6oyZDr22E3ychjM%'

PLATFORM_MAP = {
    1: "Garena", 3: "Facebook", 4: "Guest", 5: "VK",
    6: "Huawei", 7: "Apple", 8: "Google", 10: "GameCenter/Line",
    11: "X (Twitter)", 13: "Apple ID", 28: "Line", 35: "TikTok"
}

# Conversation states
(
    MAIN_MENU,
    WAIT_TOKEN_BIND_INFO,
    WAIT_TOKEN_BIND_EMAIL, WAIT_EMAIL_BIND, WAIT_OTP_BIND, WAIT_SEC_CODE_BIND,
    WAIT_TOKEN_UNBIND, WAIT_UNBIND_METHOD, WAIT_OTP_UNBIND, WAIT_SEC_CODE_UNBIND,
    WAIT_TOKEN_CHANGE, WAIT_CHANGE_METHOD, WAIT_OTP_CHANGE_OLD, WAIT_NEW_EMAIL,
    WAIT_OTP_CHANGE_NEW,
    WAIT_TOKEN_EAT,
    WAIT_TOKEN_REVOKE,
    WAIT_TOKEN_HISTORY,
    WAIT_TOKEN_BOUND,
) = range(19)

# User data store (per session)
user_data_store = {}

# ===================== CRYPTO =====================
def enc(d): return AES.new(AeSkEy, AES.MODE_CBC, AeSiV).encrypt(pad(d, 16))
def dec(d): return unpad(AES.new(AeSkEy, AES.MODE_CBC, AeSiV).decrypt(d), 16)

# ===================== HELPERS =====================
def convert_seconds(s):
    d, h = divmod(s, 86400)
    h, m = divmod(h, 3600)
    m, s = divmod(m, 60)
    return f"{d}d {h}h {m}m {s}s"

def build_majorlogin(tok, open_id, p_type):
    m = mLpB.MajorLogin()
    m.event_time = str(datetime.now())[:-7]
    m.game_name = "free fire"
    m.platform_id = p_type
    m.client_version = "1.120.1"
    m.system_software = "Android OS 9 / API-28"
    m.system_hardware = "Handheld"
    m.telecom_operator = "Verizon"
    m.network_type = "WIFI"
    m.screen_width = 1920
    m.screen_height = 1080
    m.screen_dpi = "280"
    m.processor_details = "ARM64 FP ASIMD AES VMH | 2865 | 4"
    m.memory = 3003
    m.gpu_renderer = "Adreno (TM) 640"
    m.gpu_version = "OpenGL ES 3.1 v1.46"
    m.unique_device_id = "Google|34a7dcdf-a7d5-4cb6-8d7e-3b0e448a0c57"
    m.client_ip = "223.191.51.89"
    m.language = "en"
    m.open_id = open_id
    m.open_id_type = str(p_type)
    m.device_type = "Handheld"
    m.access_token = tok
    m.platform_sdk_id = 1
    m.client_using_version = "7428b253defc164018c604a1ebbfebdf"
    m.login_by = 3
    m.channel_type = 3
    m.cpu_type = 2
    m.cpu_architecture = "64"
    m.client_version_code = "2019118695"
    m.login_open_id_type = p_type
    m.origin_platform_type = str(p_type)
    m.primary_platform_type = str(p_type)
    return enc(m.SerializeToString())

def get_open_id(access_token):
    try:
        r = requests.get(
            f"https://100067.connect.garena.com/oauth/token/inspect?token={access_token}",
            headers={"User-Agent": "Mozilla/5.0"}, timeout=5
        ).json()
        oId = r.get("open_id")
        if oId: return oId
    except: pass
    try:
        uid_res = requests.get(
            "https://prod-api.reward.ff.garena.com/redemption/api/auth/inspect_token/",
            headers={"access-token": access_token, "user-agent": "Mozilla/5.0"},
            verify=False, timeout=5
        ).json()
        uid = uid_res.get("uid")
        if uid:
            openid_res = requests.post(
                "https://topup.pk/api/auth/player_id_login",
                json={"app_id": 100067, "login_id": str(uid)},
                verify=False, timeout=5
            ).json()
            return openid_res.get("open_id")
    except: pass
    return None

def get_jwt_from_token(access_token, open_id=None):
    if not open_id:
        open_id = get_open_id(access_token)
    if not open_id:
        return None
    headers = {
        "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 11; SM-S908E Build/TP1A.220624.014)",
        "Connection": "Keep-Alive", "Accept-Encoding": "gzip",
        "Content-Type": "application/octet-stream", "Expect": "100-continue",
        "X-GA": "v1 1", "X-Unity-Version": "2018.4.11f1", "ReleaseVersion": "OB52"
    }
    for p_type in [8, 3, 4, 6]:
        try:
            pl = build_majorlogin(access_token, open_id, p_type)
            x = requests.post("https://loginbp.ggpolarbear.com/MajorLogin",
                              headers=headers, data=pl, timeout=10, verify=False)
            if x.status_code == 200:
                res = mLrPb.MajorLoginRes()
                try: res.ParseFromString(dec(x.content))
                except: res.ParseFromString(x.content)
                if res.token:
                    return res.token
        except: continue
    return None

def get_player_info(access_token):
    try:
        player_url = f"https://api-otrss.garena.com/support/callback/?access_token={access_token}"
        p_res = requests.get(player_url, headers={"User-Agent": "Mozilla/5.0"},
                             timeout=15, allow_redirects=True)
        params = urllib.parse.parse_qs(urllib.parse.urlparse(p_res.url).query)
        return {
            "uid": params.get("account_id", ["Unknown"])[0],
            "nickname": params.get("nickname", ["Unknown"])[0],
            "region": params.get("region", ["Unknown"])[0],
        }
    except:
        return {"uid": "Unknown", "nickname": "Unknown", "region": "Unknown"}

def get_bind_info(access_token):
    url = "https://100067.connect.garena.com/game/account_security/bind:get_bind_info"
    headers = {'User-Agent': "GarenaMSDK/4.0.30", 'Accept-Encoding': "gzip"}
    try:
        r = requests.get(url, params={'app_id': "100067", 'access_token': access_token},
                         headers=headers, timeout=15)
        return r.json()
    except:
        return {}

def read_varint(data, offset):
    res = 0; shift = 0
    while True:
        if offset >= len(data): break
        b = data[offset]; offset += 1
        res |= (b & 0x7f) << shift
        if not (b & 0x80): break
        shift += 7
    return res, offset

def parse_record(data):
    rec = {}; offset = 0
    while offset < len(data):
        tag, offset = read_varint(data, offset)
        wt, f = tag & 7, tag >> 3
        if wt == 0:
            val, offset = read_varint(data, offset)
            if f == 1: rec['ts'] = val
            elif f == 2: rec['ram'] = val
        elif wt == 2:
            length, offset = read_varint(data, offset)
            val = data[offset:offset+length]; offset += length
            if f == 3: rec['dev'] = val.decode(errors='ignore')
            elif f == 4: rec['arch'] = val.decode(errors='ignore')
        else: break
    return rec

def parse_history_protobuf(data):
    records = []; offset = 0
    while offset < len(data):
        tag, offset = read_varint(data, offset)
        wt, f = tag & 7, tag >> 3
        if wt == 0: val, offset = read_varint(data, offset)
        elif wt == 2:
            length, offset = read_varint(data, offset)
            val = data[offset:offset+length]; offset += length
            if f == 1: records.append(parse_record(val))
        else: break
    return records

# ===================== KEYBOARDS =====================
def main_menu_keyboard():
    return ReplyKeyboardMarkup([
        ["📋 Check Bind Info", "📧 Bind Email"],
        ["🔓 Unbind Email", "🔄 Change Email"],
        ["❌ Cancel Bind Request", "🍪 EAT → Access Token"],
        ["🚫 Revoke Token", "📜 Login History"],
        ["🔗 Bound Accounts", "👨‍💻 Owner Details"],
    ], resize_keyboard=True)



def unbind_method_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📩 Via OTP", callback_data="unbind_otp"),
         InlineKeyboardButton("🔑 Via Security Code", callback_data="unbind_sec")],
        [InlineKeyboardButton("🔙 Cancel", callback_data="main_menu")]
    ])

def change_method_keyboard():
    return InlineKeyboardMarkup([
        [InlineKeyboardButton("📩 Via OTP", callback_data="change_otp"),
         InlineKeyboardButton("🔑 Via Security Code", callback_data="change_sec")],
        [InlineKeyboardButton("🔙 Cancel", callback_data="main_menu")]
    ])

# ===================== HANDLERS =====================
async def start(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    text = (
        "🔥 <b>LAPATA Bind Tool Bot</b>\n\n"
        "Owner: @LAPATA\n"
        "Status: SAFE &amp; SECURE ✅\n\n"
        "Neeche se option choose karo:"
    )
    if update.message:
        await update.message.reply_text(text, parse_mode="HTML", reply_markup=main_menu_keyboard())
    else:
        await update.callback_query.message.reply_text(text, parse_mode="HTML", reply_markup=main_menu_keyboard())
    return MAIN_MENU

async def menu_text_handler(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    # Reset any ongoing conversation
    ctx.user_data.clear()
    text = update.message.text.strip()
    btn_map = {
        "📋 Check Bind Info": "bind_info",
        "📧 Bind Email": "bind_email",
        "🔓 Unbind Email": "unbind_email",
        "🔄 Change Email": "change_email",
        "❌ Cancel Bind Request": "cancel_bind",
        "🍪 EAT → Access Token": "eat_token",
        "🚫 Revoke Token": "revoke_token",
        "📜 Login History": "login_history",
        "🔗 Bound Accounts": "bound_accounts",
        "👨‍💻 Owner Details": "owner_details",
    }
    action = btn_map.get(text)
    if not action:
        return MAIN_MENU

    if action == "bind_info":
        await update.message.reply_text("📋 <b>Check Bind Info</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_BIND_INFO
    elif action == "bind_email":
        await update.message.reply_text("📧 <b>Bind Email</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_BIND_EMAIL
    elif action == "unbind_email":
        await update.message.reply_text("🔓 <b>Unbind Email</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_UNBIND
    elif action == "change_email":
        await update.message.reply_text("🔄 <b>Change Bind Email</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_CHANGE
    elif action == "cancel_bind":
        await update.message.reply_text("❌ <b>Cancel Bind Request</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        ctx.user_data["action"] = "cancel_bind"
        return WAIT_TOKEN_BIND_INFO
    elif action == "eat_token":
        await update.message.reply_text("🍪 <b>EAT to Access Token</b>\n\nEAT token ya callback URL bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_EAT
    elif action == "revoke_token":
        await update.message.reply_text("🚫 <b>Revoke Access Token</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_REVOKE
    elif action == "login_history":
        await update.message.reply_text("📜 <b>Login History</b>\n\nAccess Token ya JWT Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_HISTORY
    elif action == "bound_accounts":
        await update.message.reply_text("🔗 <b>Bound Accounts</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_BOUND
    elif action == "owner_details":
        owner_text = (
            "👨‍💻 <b>Owner Info</b>\n\n"
            "Owner: LAPATA\n"
            "Telegram: @LAPATA\n"
            "Channel: t.me/*******\n"
            "Group: t.me/*******\n"
            "Version: v2.0 (Premium/Secure)"
        )
        await update.message.reply_text(owner_text, parse_mode="HTML")
        return MAIN_MENU
    return MAIN_MENU

async def main_menu_callback(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    query = update.callback_query
    await query.answer()
    data = query.data

    if data == "main_menu":
        return await start(update, ctx)

    elif data == "bind_info":
        await query.edit_message_text("📋 <b>Check Bind Info</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_BIND_INFO

    elif data == "bind_email":
        await query.edit_message_text("📧 <b>Bind Email</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_BIND_EMAIL

    elif data == "unbind_email":
        await query.edit_message_text("🔓 <b>Unbind Email</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_UNBIND

    elif data == "change_email":
        await query.edit_message_text("🔄 <b>Change Bind Email</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_CHANGE

    elif data == "cancel_bind":
        await query.edit_message_text("❌ <b>Cancel Bind Request</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        ctx.user_data['action'] = 'cancel_bind'
        return WAIT_TOKEN_BIND_INFO

    elif data == "eat_token":
        await query.edit_message_text("🍪 <b>EAT to Access Token</b>\n\nEAT token ya callback URL bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_EAT

    elif data == "revoke_token":
        await query.edit_message_text("🚫 <b>Revoke Access Token</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_REVOKE

    elif data == "login_history":
        await query.edit_message_text("📜 <b>Login History</b>\n\nAccess Token ya JWT Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_HISTORY

    elif data == "bound_accounts":
        await query.edit_message_text("🔗 <b>Bound Accounts</b>\n\nAccess Token bhejo:", parse_mode="HTML")
        return WAIT_TOKEN_BOUND

    elif data == "owner_details":
        text = (
            "👨‍💻 <b>Owner Info</b>\n\n"
            "Owner: LAPATA\n"
            "Telegram: @LAPATA\n"
            "Channel: t.me/*******\n"
            "Group: t.me/*******\n"
            "Version: v2.0 (Premium/Secure)"
        )
        await query.edit_message_text(text, parse_mode="HTML")
        return MAIN_MENU

    elif data in ["unbind_otp", "unbind_sec"]:
        ctx.user_data['unbind_method'] = data
        uid = ctx.user_data.get('uid', 'N/A')
        email = ctx.user_data.get('current_email', '')
        if not email:
            await query.edit_message_text("❌ Pehle email bound nahi hai — unbind nahi ho sakta.")
            return MAIN_MENU
        if data == "unbind_otp":
            # Send OTP to existing email
            token = ctx.user_data.get('access_token', '')
            headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
            try:
                r = requests.post(
                    "https://100067.connect.garena.com/game/account_security/bind:send_otp",
                    headers=headers,
                    data={"email": email, "locale": "en_PK", "region": "PK", "app_id": "100067", "access_token": token}
                )
                res = r.json()
                if res.get("result") == 0:
                    await query.edit_message_text(f"✅ OTP bheja {email} pe!\n\nOTP enter karo:")
                    return WAIT_OTP_UNBIND
                else:
                    await query.edit_message_text(f"❌ OTP send failed: {res}")
                    return MAIN_MENU
            except Exception as e:
                await query.edit_message_text(f"❌ Error: {e}")
                return MAIN_MENU
        else:
            await query.edit_message_text("🔑 6-digit security code enter karo:")
            return WAIT_SEC_CODE_UNBIND

    elif data in ["change_otp", "change_sec"]:
        ctx.user_data['change_method'] = data
        email = ctx.user_data.get('current_email', '')
        token = ctx.user_data.get('access_token', '')
        if not email:
            await query.edit_message_text("❌ Koi bound email nahi — change nahi ho sakta.")
            return MAIN_MENU
        if data == "change_otp":
            headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
            try:
                r = requests.post(
                    "https://100067.connect.garena.com/game/account_security/bind:send_otp",
                    headers=headers,
                    data={"email": email, "locale": "en_PK", "region": "PK", "app_id": "100067", "access_token": token}
                )
                if r.json().get("result") == 0:
                    await query.edit_message_text(f"✅ OTP bheja {email} pe!\n\nOTP enter karo:")
                    return WAIT_OTP_CHANGE_OLD
                else:
                    await query.edit_message_text(f"❌ OTP failed: {r.text}")
                    return MAIN_MENU
            except Exception as e:
                await query.edit_message_text(f"❌ Error: {e}")
                return MAIN_MENU
        else:
            await query.edit_message_text("🔑 6-digit security code enter karo:")
            return WAIT_OTP_CHANGE_OLD

    return MAIN_MENU

# ---- BIND INFO ----
async def handle_bind_info_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    action = ctx.user_data.get('action', '')
    msg = await update.message.reply_text("⏳ Fetching info...")

    player = get_player_info(token)
    bind = get_bind_info(token)

    email = bind.get("email", "")
    email_to_be = bind.get("email_to_be", "")
    countdown = bind.get("request_exec_countdown", 0)
    result_code = bind.get("result", -1)

    text = (
        f"📋 <b>Bind Info</b>\n\n"
        f"👤 UID: {player['uid']}\n"
        f"🎮 Nickname: {player['nickname']}\n"
        f"🌍 Region: {player['region']}\n\n"
        f"📧 Current Email: {email or 'None'}\n"
        f"📨 Pending Email: {email_to_be or 'None'}\n"
        f"⏱ Countdown: {convert_seconds(countdown) if email_to_be else 'N/A'}\n"
        f"✅ Result: {'SUCCESS' if result_code == 0 else f'FAILED ({result_code})'}"
    )

    if action == 'cancel_bind' and email_to_be:
        # Cancel bind request
        try:
            headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
            r = requests.post(
                "https://100067.connect.garena.com/game/account_security/bind:cancel_bind_request",
                headers=headers,
                data={"app_id": "100067", "access_token": token}
            )
            res = r.json()
            cancel_status = "✅ CANCELLED" if res.get("result") == 0 else f"❌ FAILED: {res}"
            text += f"\n\n❌ Cancel Request: {cancel_status}"
        except Exception as e:
            text += f"\n\n❌ Cancel Error: {e}"
        ctx.user_data['action'] = ''

    await msg.edit_text(text, parse_mode="HTML")
    return MAIN_MENU

# ---- BIND EMAIL ----
async def handle_bind_email_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    ctx.user_data['access_token'] = token
    player = get_player_info(token)
    bind = get_bind_info(token)
    email = bind.get("email", "None")
    text = (
        f"👤 UID: {player['uid']} | {player['nickname']}\n"
        f"📧 Current Email: {email}\n\n"
        f"Naya email bhejo jise bind karna hai:"
    )
    await update.message.reply_text(text)
    return WAIT_EMAIL_BIND

async def handle_bind_email_input(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    email = update.message.text.strip()
    ctx.user_data['bind_email'] = email
    token = ctx.user_data.get('access_token', '')
    msg = await update.message.reply_text(f"⏳ OTP bhej raha hoon {email} pe...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:send_otp",
            headers=headers,
            data={"email": email, "locale": "en_PK", "region": "PK", "app_id": "100067", "access_token": token}
        )
        res = r.json()
        if res.get("result") == 0:
            await msg.edit_text(f"✅ OTP bheja!\n\nOTP enter karo:")
            return WAIT_OTP_BIND
        else:
            await msg.edit_text(f"❌ OTP failed: {res}")
            return MAIN_MENU
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
        return MAIN_MENU

async def handle_bind_otp(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    otp = update.message.text.strip()
    token = ctx.user_data.get('access_token', '')
    email = ctx.user_data.get('bind_email', '')
    msg = await update.message.reply_text("⏳ OTP verify ho raha hai...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:verify_otp",
            headers=headers,
            data={"app_id": "100067", "access_token": token, "email": email, "code": otp, "otp": otp, "type": "1"}
        )
        res = r.json()
        verifier_token = res.get("verifier_token", "")
        if not verifier_token:
            await msg.edit_text("❌ OTP verify failed ya verifier token nahi mila.")
            return MAIN_MENU
        ctx.user_data['verifier_token'] = verifier_token
        await msg.edit_text("✅ OTP Verified!\n\n6-digit security code set karo:")
        return WAIT_SEC_CODE_BIND
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
        return MAIN_MENU

async def handle_bind_sec_code(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    sec_code = update.message.text.strip()
    token = ctx.user_data.get('access_token', '')
    email = ctx.user_data.get('bind_email', '')
    verifier_token = ctx.user_data.get('verifier_token', '')
    msg = await update.message.reply_text("⏳ Bind request create ho rahi hai...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:create_bind_request",
            headers=headers,
            data={"email": email, "app_id": "100067", "access_token": token,
                  "verifier_token": verifier_token, "secondary_password": sec_code}
        )
        res = r.json()
        if res.get("result") == 0:
            await msg.edit_text(f"✅ Email Bind Successful!\nEmail: {email}")
        else:
            await msg.edit_text(f"❌ Bind Failed: {res}")
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

# ---- UNBIND EMAIL ----
async def handle_unbind_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    ctx.user_data['access_token'] = token
    player = get_player_info(token)
    bind = get_bind_info(token)
    email = bind.get("email", "")
    ctx.user_data['current_email'] = email
    text = (
        f"👤 {player['nickname']} ({player['uid']})\n"
        f"📧 Bound Email: {email or 'None'}\n\n"
        "Unbind method choose karo:"
    )
    await update.message.reply_text(text, reply_markup=unbind_method_keyboard())
    return WAIT_UNBIND_METHOD

async def handle_unbind_otp(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    otp = update.message.text.strip()
    token = ctx.user_data.get('access_token', '')
    email = ctx.user_data.get('current_email', '')
    msg = await update.message.reply_text("⏳ Identity verify ho rahi hai...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:verify_identity",
            headers=headers,
            data={"email": email, "app_id": "100067", "access_token": token, "otp": otp}
        )
        identity_token = r.json().get("identity_token", "")
        if not identity_token:
            await msg.edit_text("❌ Identity verify failed.")
            return MAIN_MENU
        ctx.user_data['identity_token'] = identity_token
        # Now unbind
        r2 = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:create_unbind_request",
            headers=headers,
            data={"email": email, "app_id": "100067", "access_token": token, "identity_token": identity_token}
        )
        res = r2.json()
        if res.get("result") == 0:
            await msg.edit_text("✅ Email Unbind Successful!")
        else:
            await msg.edit_text(f"❌ Unbind Failed: {res}")
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

async def handle_unbind_sec_code(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    sec_code = update.message.text.strip()
    token = ctx.user_data.get('access_token', '')
    email = ctx.user_data.get('current_email', '')
    hashed = hashlib.sha256(sec_code.encode()).hexdigest()
    msg = await update.message.reply_text("⏳ Security code verify ho raha hai...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:verify_identity",
            headers=headers,
            data={"email": email, "app_id": "100067", "access_token": token, "secondary_password": hashed}
        )
        identity_token = r.json().get("identity_token", "")
        if not identity_token:
            await msg.edit_text("❌ Security code verify failed.")
            return MAIN_MENU
        r2 = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:create_unbind_request",
            headers=headers,
            data={"email": email, "app_id": "100067", "access_token": token, "identity_token": identity_token}
        )
        res = r2.json()
        if res.get("result") == 0:
            await msg.edit_text("✅ Email Unbind Successful!")
        else:
            await msg.edit_text(f"❌ Unbind Failed: {res}")
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

# ---- CHANGE EMAIL ----
async def handle_change_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    ctx.user_data['access_token'] = token
    player = get_player_info(token)
    bind = get_bind_info(token)
    email = bind.get("email", "")
    ctx.user_data['current_email'] = email
    if not email:
        await update.message.reply_text("❌ Koi bound email nahi — change nahi ho sakta.")
        return MAIN_MENU
    text = (
        f"👤 {player['nickname']} ({player['uid']})\n"
        f"📧 Current Email: {email}\n\n"
        "Change method choose karo:"
    )
    await update.message.reply_text(text, reply_markup=change_method_keyboard())
    return WAIT_CHANGE_METHOD

async def handle_change_otp_old(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    otp = update.message.text.strip()
    token = ctx.user_data.get('access_token', '')
    email = ctx.user_data.get('current_email', '')
    method = ctx.user_data.get('change_method', '')
    msg = await update.message.reply_text("⏳ Verifying...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        if method == "change_otp":
            data = {"email": email, "app_id": "100067", "access_token": token, "otp": otp}
        else:
            hashed = hashlib.sha256(otp.encode()).hexdigest()
            data = {"email": email, "app_id": "100067", "access_token": token, "secondary_password": hashed}
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:verify_identity",
            headers=headers, data=data
        )
        identity_token = r.json().get("identity_token", "")
        if not identity_token:
            await msg.edit_text("❌ Verification failed.")
            return MAIN_MENU
        ctx.user_data['identity_token'] = identity_token
        await msg.edit_text("✅ Verified!\n\nNaya email bhejo:")
        return WAIT_NEW_EMAIL
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
        return MAIN_MENU

async def handle_new_email(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    new_email = update.message.text.strip()
    ctx.user_data['new_email'] = new_email
    token = ctx.user_data.get('access_token', '')
    msg = await update.message.reply_text(f"⏳ OTP bhej raha hoon {new_email} pe...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:send_otp",
            headers=headers,
            data={"email": new_email, "locale": "en_PK", "region": "PK", "app_id": "100067", "access_token": token}
        )
        if r.json().get("result") == 0:
            await msg.edit_text(f"✅ OTP bheja!\n\nOTP enter karo:")
            return WAIT_OTP_CHANGE_NEW
        else:
            await msg.edit_text(f"❌ OTP failed: {r.text}")
            return MAIN_MENU
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
        return MAIN_MENU

async def handle_change_otp_new(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    otp = update.message.text.strip()
    token = ctx.user_data.get('access_token', '')
    new_email = ctx.user_data.get('new_email', '')
    identity_token = ctx.user_data.get('identity_token', '')
    msg = await update.message.reply_text("⏳ New email verify ho rahi hai...")
    headers = {"User-Agent": "GarenaMSDK/4.0.30", "Content-Type": "application/x-www-form-urlencoded"}
    try:
        r = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:verify_otp",
            headers=headers,
            data={"email": new_email, "app_id": "100067", "access_token": token, "otp": otp}
        )
        verifier_token = r.json().get("verifier_token", "")
        if not verifier_token:
            await msg.edit_text("❌ OTP verify failed.")
            return MAIN_MENU
        r2 = requests.post(
            "https://100067.connect.garena.com/game/account_security/bind:create_rebind_request",
            headers=headers,
            data={"identity_token": identity_token, "email": new_email, "app_id": "100067",
                  "verifier_token": verifier_token, "access_token": token}
        )
        res = r2.json()
        if res.get("result") == 0:
            await msg.edit_text(f"✅ Email Change Successful!\nNew Email: {new_email}")
        else:
            await msg.edit_text(f"❌ Change Failed: {res}")
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

# ---- EAT TOKEN ----
async def handle_eat_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    eat_input = update.message.text.strip()
    msg = await update.message.reply_text("⏳ EAT resolve ho raha hai...")
    try:
        # Extract eat from URL if needed
        if "?" in eat_input:
            params = urllib.parse.parse_qs(urllib.parse.urlparse(eat_input).query)
            eat = params.get('eat', [None])[0]
        else:
            eat = eat_input

        api_url = f"https://api-otrss.garena.com/support/callback/?access_token={eat}"
        r = requests.get(api_url, headers={"User-Agent": "Mozilla/5.0"}, allow_redirects=True, timeout=10)
        final_params = urllib.parse.parse_qs(urllib.parse.urlparse(r.url).query)
        access_token = final_params.get('access_token', [None])[0]

        if not access_token:
            await msg.edit_text("❌ EAT resolve nahi hua. Token expired ho sakta hai.")
            return MAIN_MENU

        player = get_player_info(access_token)
        text = (
            f"✅ EAT Resolved!\n\n"
            f"Access Token:\n`{access_token}`\n\n"
            f"👤 {player['nickname']} ({player['uid']})\n"
            f"🌍 {player['region']}"
        )
        await msg.edit_text(text, parse_mode="HTML")
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

# ---- REVOKE TOKEN ----
async def handle_revoke_token(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    msg = await update.message.reply_text("⏳ Token verify ho raha hai...")
    try:
        headers = {"User-Agent": "GarenaMSDK/4.0.19P9", "Accept-Encoding": "gzip"}
        r = requests.get(
            f"https://100067.connect.garena.com/oauth/token/inspect?token={token}",
            headers=headers, timeout=10
        ).json()
        nickname = r.get("nickname", "Unknown")
        account_id = r.get("account_id", "Unknown")
        region = r.get("region", "Unknown")
        if r.get("error"):
            await msg.edit_text(f"❌ Token invalid: {r.get('error_description', '')}")
            return MAIN_MENU

        refresh_token = "1380dcb63ab3a077dc05bdf0b25ba4497c403a5b4eae96d7203010eafa6c83a8"
        logout_url = f"https://100067.connect.garena.com/oauth/logout?access_token={token}&refresh_token={refresh_token}"
        logout_res = requests.get(logout_url, headers=headers, timeout=15)

        if logout_res.status_code == 200 and "error" not in logout_res.text:
            text = (
                f"✅ Token Revoked!\n\n"
                f"👤 {nickname}\n"
                f"🆔 {account_id}\n"
                f"🌍 {region}\n"
                f"Status: Successfully Logged Out"
            )
        else:
            text = f"❌ Revoke Failed!\n{logout_res.text[:200]}"
        await msg.edit_text(text)
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

# ---- LOGIN HISTORY ----
async def handle_login_history(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    msg = await update.message.reply_text("⏳ Login history fetch ho rahi hai...")
    try:
        jwt_token = None
        if token.startswith("ey") and "." in token:
            jwt_token = token
        else:
            open_id = get_open_id(token)
            if not open_id:
                await msg.edit_text("❌ Open ID extract nahi hua. Token invalid ho sakta hai.")
                return MAIN_MENU
            jwt_token = get_jwt_from_token(token, open_id)

        if not jwt_token:
            await msg.edit_text("❌ JWT token nahi mila.")
            return MAIN_MENU

        # Decode player info from JWT
        try:
            payload_b64 = jwt_token.split('.')[1]
            payload_b64 += "=" * ((4 - len(payload_b64) % 4) % 4)
            decoded = json.loads(base64.urlsafe_b64decode(payload_b64).decode('utf-8'))
            name = urllib.parse.unquote(decoded.get("nickname", "Unknown"))
            uid = decoded.get("account_id", "Unknown")
            region = decoded.get("lock_region", "Unknown")
            p_id = decoded.get("external_type", 0)
            platform = PLATFORM_MAP.get(p_id, f"Unknown ({p_id})")
        except:
            name = uid = region = platform = "Unknown"

        hH = {
            "Expect": "100-continue",
            "Authorization": f"Bearer {jwt_token}",
            "X-Unity-Version": "2018.4.11f1", "X-GA": "v1 1", "ReleaseVersion": "OB52",
            "Content-Type": "application/x-www-form-urlencoded",
            "User-Agent": "Dalvik/2.1.0 (Linux; U; Android 9; G011A Build/PI)",
            "Host": "client.ind.freefiremobile.com", "Connection": "close"
        }
        r = requests.post("https://client.ind.freefiremobile.com/GetLoginHistory",
                          headers=hH, data=enc(b""), timeout=15, verify=False)
        try: d = dec(r.content)
        except: d = r.content
        records = parse_history_protobuf(d)

        text = (
            f"📜 <b>Login History</b>\n\n"
            f"👤 {name} ({uid})\n"
            f"🌍 {region} | {platform}\n\n"
        )
        if not records:
            text += "No login history found."
        else:
            for i, rec in enumerate(records, 1):
                ts_raw = rec.get('ts', 0)
                try: date_str = datetime.fromtimestamp(ts_raw).strftime('%Y-%m-%d %H:%M:%S')
                except: date_str = "Invalid"
                text += (
                    f"Record #{i}\n"
                    f"Date: {date_str}\n"
                    f"Device: {rec.get('dev', 'Unknown')}\n"
                    f"Arch: {rec.get('arch', 'Unknown')}\n"
                    f"RAM: {rec.get('ram', 0)} MB\n\n"
                )
        await msg.edit_text(text, parse_mode="HTML")
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

# ---- BOUND ACCOUNTS ----
async def handle_bound_accounts(update: Update, ctx: ContextTypes.DEFAULT_TYPE):
    token = update.message.text.strip()
    msg = await update.message.reply_text("⏳ Bound accounts fetch ho rahe hain...")
    try:
        headers = {"User-Agent": "GarenaMSDK/4.0.19P9", "Accept-Encoding": "gzip"}
        r = requests.get(
            "https://100067.connect.garena.com/bind/app/platform/info/get",
            params={"access_token": token}, headers=headers, timeout=10
        )
        d = r.json()
        bounded = d.get("bounded_accounts", [])
        available = d.get("available_platforms", [])

        text = "🔗 <b>Bound Accounts</b>\n\n"
        text += "Bound Platforms:\n"
        if bounded:
            for p in bounded:
                text += f"  ✅ {PLATFORM_MAP.get(p, f'Unknown ({p})')}\n"
        else:
            text += "  None\n"

        text += "\nAvailable to Bind:\n"
        if available:
            for p in available:
                text += f"  ⬜ {PLATFORM_MAP.get(p, f'Unknown ({p})')}\n"
        else:
            text += "  None\n"

        await msg.edit_text(text, parse_mode="HTML")
    except Exception as e:
        await msg.edit_text(f"❌ Error: {e}")
    return MAIN_MENU

# ===================== MAIN =====================
if __name__ == "__main__":
    print("🔥 LAPATA Bind Tool Bot chal raha hai...")

    app = ApplicationBuilder().token(BOT_TOKEN).build()

    conv_handler = ConversationHandler(
        entry_points=[
            CommandHandler("start", start),
            CallbackQueryHandler(main_menu_callback),
        ],
        states={
            MAIN_MENU: [MessageHandler(filters.TEXT & ~filters.COMMAND, menu_text_handler), CallbackQueryHandler(main_menu_callback)],
            WAIT_TOKEN_BIND_INFO: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_bind_info_token),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_TOKEN_BIND_EMAIL: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_bind_email_token),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_EMAIL_BIND: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_bind_email_input),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_OTP_BIND: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_bind_otp),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_SEC_CODE_BIND: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_bind_sec_code),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_TOKEN_UNBIND: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_unbind_token),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_UNBIND_METHOD: [CallbackQueryHandler(main_menu_callback)],
            WAIT_OTP_UNBIND: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_unbind_otp),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_SEC_CODE_UNBIND: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_unbind_sec_code),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_TOKEN_CHANGE: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_change_token),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_CHANGE_METHOD: [CallbackQueryHandler(main_menu_callback)],
            WAIT_OTP_CHANGE_OLD: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_change_otp_old),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_NEW_EMAIL: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_new_email),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_OTP_CHANGE_NEW: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_change_otp_new),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_TOKEN_EAT: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_eat_token),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_TOKEN_REVOKE: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_revoke_token),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_TOKEN_HISTORY: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_login_history),
                CallbackQueryHandler(main_menu_callback),
            ],
            WAIT_TOKEN_BOUND: [
                MessageHandler(filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), menu_text_handler),
                MessageHandler(filters.TEXT & ~filters.COMMAND & ~filters.Regex("^(📋 Check Bind Info|📧 Bind Email|🔓 Unbind Email|🔄 Change Email|❌ Cancel Bind Request|🍪 EAT → Access Token|🚫 Revoke Token|📜 Login History|🔗 Bound Accounts|👨‍💻 Owner Details)$"), handle_bound_accounts),
                CallbackQueryHandler(main_menu_callback),
            ],
        },
        fallbacks=[CommandHandler("start", start)],
        per_message=False,
    )

    app.add_handler(conv_handler)
    app.run_polling()

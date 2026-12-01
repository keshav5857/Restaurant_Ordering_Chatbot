import os, json, re
from pathlib import Path
import pandas as pd
import streamlit as st
from openai import OpenAI

st.set_page_config(page_title="Restaurant Ordering Bot", page_icon="🍽️")
st.title("🍽️ Restaurant Ordering Bot")
st.write("Ask to see the menu, place an order, check your bill, or confirm it.")

menu_df = pd.read_csv(Path(__file__).parent / "menu.csv")
menu_df["price"] = pd.to_numeric(menu_df["price"]).astype(int)
menu = {r.item.lower(): int(r.price) for r in menu_df.itertuples()}
menu_text = "\\n".join(f"- {k}: ₹{v}" for k, v in menu.items())

SYSTEM_PROMPT = f"""
You are a restaurant ordering assistant. Use ONLY this menu:
{menu_text}

Return ONLY JSON with keys:
"action" (one of show_menu, add_items, view_bill, confirm_order, cancel_order, unknown),
"items" (array of objects with exact "item" menu name and integer "quantity"),
"reply" (short response).
If quantity is omitted, use 1. Never invent items or prices. Do not calculate totals.
Use show_menu when asked for menu, add_items for food orders, view_bill for bill/total,
confirm_order when customer confirms, cancel_order when customer cancels, otherwise unknown.
"""

def offline_extract(msg):
    s = msg.lower()
    if "menu" in s: return {"action":"show_menu","items":[],"reply":"Here is our menu."}
    if any(w in s for w in ["bill","total","amount"]): return {"action":"view_bill","items":[],"reply":""}
    if any(w in s for w in ["confirm","place order","checkout"]): return {"action":"confirm_order","items":[],"reply":""}
    if "cancel" in s: return {"action":"cancel_order","items":[],"reply":""}
    found = []
    for name in menu:
        if name in s:
            m = re.search(rf"\\b(\\d+)\\s+{re.escape(name)}s?\\b", s)
            found.append({"item":name,"quantity":int(m.group(1)) if m else 1})
    if found: return {"action":"add_items","items":found,"reply":"Added your items."}
    return {"action":"unknown","items":[],"reply":"Try: '2 pizzas and 1 burger', or ask to see the menu."}

def get_intent(msg, key):
    if not key:
        return offline_extract(msg), "Demo mode"
    client = OpenAI(api_key=key)
    result = client.chat.completions.create(
        model=os.getenv("OPENAI_MODEL", "gpt-4o-mini"),
        messages=[{"role":"system","content":SYSTEM_PROMPT},{"role":"user","content":msg}],
        response_format={"type":"json_object"},
        temperature=0
    )
    return json.loads(result.choices[0].message.content), "LLM"

if "order" not in st.session_state: st.session_state.order = {}
if "chat" not in st.session_state:
    st.session_state.chat = [{"role":"assistant","content":"Hello! Welcome. Ask me to show the menu or tell me what you want to order."}]

with st.sidebar:
    st.subheader("Menu")
    st.dataframe(menu_df.rename(columns={"item":"Food","price":"Price (₹)"}), hide_index=True)
    api_key = st.text_input("OpenAI API key (optional for demo)", type="password")
    st.caption("Enter a valid API key to enable LLM JSON extraction. Without it, demo parsing is used.")
    if st.button("Clear order"):
        st.session_state.order = {}
        st.rerun()

for m in st.session_state.chat:
    with st.chat_message(m["role"]): st.markdown(m["content"])

def current_bill():
    rows, total = [], 0
    for name, qty in st.session_state.order.items():
        amount = menu[name] * qty
        total += amount
        rows.append((name.title(), qty, menu[name], amount))
    return rows, total

if prompt := st.chat_input("Example: I want 2 pizzas and 1 burger"):
    st.session_state.chat.append({"role":"user","content":prompt})
    with st.chat_message("user"): st.markdown(prompt)
    try:
        data, mode = get_intent(prompt, api_key)
        action = data.get("action","unknown")
        if action == "show_menu":
            answer = "### Our Menu\\n" + "\\n".join(f"- **{r.item}** — ₹{r.price}" for r in menu_df.itertuples())
        elif action == "add_items":
            added, unavailable = [], []
            for x in data.get("items",[]):
                name = str(x.get("item","")).lower().strip()
                try: qty = int(x.get("quantity",1))
                except: qty = 1
                if name in menu and qty > 0:
                    st.session_state.order[name] = st.session_state.order.get(name,0) + qty
                    added.append(f"{qty} × {name.title()}")
                elif name: unavailable.append(name)
            answer = ("Added: " + ", ".join(added) + ".") if added else "I couldn't find a valid menu item in that order."
            if unavailable: answer += " Unavailable: " + ", ".join(unavailable) + "."
        elif action == "view_bill":
            rows, total = current_bill()
            if rows:
                answer = "| Item | Qty | Unit price | Amount |\\n|---|---:|---:|---:|\\n"
                answer += "\\n".join(f"| {n} | {q} | ₹{p} | ₹{a} |" for n,q,p,a in rows)
                answer += f"\\n\\n**Total: ₹{total}**"
            else: answer = "Your order is empty. Add some items first."
        elif action == "confirm_order":
            rows, total = current_bill()
            answer = f"✅ **Order confirmed! Total amount: ₹{total}. Thank you!**" if rows else "Your order is empty. Add items before confirming."
        elif action == "cancel_order":
            st.session_state.order = {}
            answer = "Your order has been cancelled."
        else:
            answer = data.get("reply") or "Sorry, I didn't understand. Ask to see the menu or tell me your order."
        answer += f"\\n\\n_{mode}_"
    except Exception as e:
        answer = f"Error: {e}. Check your API key and internet connection."
    st.session_state.chat.append({"role":"assistant","content":answer})
    st.rerun()

with st.expander("Current order summary"):
    rows, total = current_bill()
    if rows:
        st.table(pd.DataFrame(rows, columns=["Item","Quantity","Unit price (₹)","Amount (₹)"]))
        st.subheader(f"Total: ₹{total}")
    else: st.info("No items ordered yet.")

"""Local NovaPay chat. Each turn uses the question and the indexed manual only."""
import json
from pathlib import Path

import streamlit as st

from rag import answer

st.set_page_config(page_title="NovaPay · HR assistant", page_icon="📖")
questions = [row["question"] for row in json.loads(
    Path(__file__).with_name("assessment.json").read_text(encoding="utf-8")
)]
history = st.session_state.setdefault("history", [])


def show_result(result):
    with st.chat_message("assistant", avatar=":material/menu_book:"):
        st.markdown(result["answer"].replace("$", r"\$") if result["sources"] else "`[not found]`")
        if result["sources"]:
            st.caption("NovaPay HR Manual  ·  " + ", ".join(
                f"Page {page}" for page in result["sources"]))


with st.sidebar:
    st.header("NovaPay")
    st.caption("PEOPLE OPERATIONS")
    st.divider()
    st.markdown("**:material/menu_book:  Global HR Manual**")
    st.caption("50 pages  ·  Local PDF")
    st.write("Each question is answered independently. If the manual has no matching passage, you’ll see `[not found]`.")
    st.divider()
    if st.button("Clear conversation", icon=":material/delete_outline:", disabled=not history):
        history.clear()
        st.rerun()
    st.caption("Chat history lasts for this browser session.")

st.caption("NOVAPAY   /   EMPLOYEE SUPPORT")
st.title("Ask HR")
st.write("Find a policy in the handbook and see the page it came from.")
selected = None
with st.expander("Try an assessment question", expanded=not history):
    for i, question in enumerate(questions, 1):
        if st.button(question, key=f"q{i}", use_container_width=True):
            selected = question

for question, result in history:
    with st.chat_message("user"):
        st.text(question)
    show_result(result)

typed = st.chat_input("Try “leave policy”, “hotel cap” or “ESOP”…", max_chars=600)
prompt = (typed or selected or "").strip()
if prompt:
    with st.chat_message("user"):
        st.text(prompt)
    try:
        with st.spinner("Searching the manual…"):
            response = answer(prompt)
    except FileNotFoundError:
        st.error("Manual unavailable. Set PDF_PATH or place assigned.pdf in the project folder.")
    except ValueError:
        st.error("Check that the selected file is the original NovaPay manual.")
    except Exception:
        st.error("The search failed. Check the local PDF, embedding model and database.")
    else:
        history.append((prompt, response))
        st.rerun()

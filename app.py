import json
import streamlit as st
from common import out
from guards import guard
from rag import Store, FALLBACK, REFUSAL


@st.cache_resource
def load_store(strategy):
    return Store(strategy)


st.title("Airtel Care Desk")
config = json.loads((out / "rag_choice.json").read_text())
store = load_store(config["strategy"])
history = st.session_state.setdefault("history", [])
question = st.text_input("Ask the care desk", key="question")
if st.button("Ask", key="ask"):
    decision = guard(question)
    if decision != "allow":
        answer = "Blocked: " + decision
        st.warning(answer)
    else:
        answer = store.answer(question, config["k"], config["threshold"])
        if answer in (FALLBACK, REFUSAL):
            st.error(answer)
        else:
            st.success(answer)
    history.append((question, answer))
st.sidebar.header("Session history")
for q, a in reversed(history):
    st.sidebar.markdown("**Question**")
    st.sidebar.text(q)
    st.sidebar.markdown(a)
    st.sidebar.divider()

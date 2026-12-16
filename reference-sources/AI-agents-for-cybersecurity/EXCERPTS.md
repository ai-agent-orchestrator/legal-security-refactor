# AI Agents for Cybersecurity 선별 코드

출처는 Omar Santos의 교육용 저장소다. 아래 발췌는 호환성 검수 자료다. 원본 저작권과 BSD 3-Clause 조건은 [LICENSE](LICENSE)에 있다.

## 검색과 종료 분기

제출판은 이 분기 개념을 규칙으로 제어하고 용어 확장 재검색을 한 번으로 제한한다. [원본 코드](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/blob/ad6c754b90acb6d78b6957db9328ff9a340ff624/part5_agents_and_tools/agentic_rag/agentic_rag_example.py#L72-L80)

```python
def decide_next(state: AgentState) -> str:
    """Decide whether to search again or finish."""

    last_msg = state["messages"][-1].content
    if "FINAL" in last_msg.upper():
        return END
    if "SEARCH" in last_msg.upper():
        return "search"
    return END
```

## 등록 도구와 실행기 연결

제출판은 로컬 검색과 입력 정책 경로를 고정한다. 예제의 상세 실행 로그 옵션은 참고용이다. [원본 코드](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/blob/ad6c754b90acb6d78b6957db9328ff9a340ff624/part5_agents_and_tools/basic_agent_and_tools.py#L80-L84)

```python
agent_executor = AgentExecutor.from_agent_and_tools(
    agent=agent,
    tools=tools,
    verbose=True,
)
```

## 질문 정규화 의도

제출판은 기존 사례 필드와 용어 사전으로 검색 질의를 변환한다. [원본 코드](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/blob/ad6c754b90acb6d78b6957db9328ff9a340ff624/part5_agents_and_tools/agent_deep_dive/agent_docstore.py#L61-L67)

```python
contextualize_q_system_prompt = (
    "Given a chat history and the latest user question "
    "which might reference context in the chat history, "
    "formulate a standalone question which can be understood "
    "without the chat history. Do NOT answer the question, just "
    "reformulate it if needed and otherwise return it as is."
)
```

## 검색 결과를 모델 문맥으로 전달

제출판은 문서 본문과 안정적인 문서 ID·판본을 함께 전달한다. [원본 코드](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/blob/ad6c754b90acb6d78b6957db9328ff9a340ff624/part4_rag_examples/basic_rag_part3.py#L49-L50)

```python
def format_docs(docs):
    return "\n\n".join(doc.page_content for doc in docs)
```

## 문서 경계에 맞춘 분할

제출판은 합성 안내문의 문단 경계를 사용한다. [원본 코드](https://github.com/ai-agent-orchestrator/AI-agents-for-cybersecurity/blob/ad6c754b90acb6d78b6957db9328ff9a340ff624/part4_rag_examples/text_splitting_deep_dive.py#L84-L86)

```python
rec_char_splitter = RecursiveCharacterTextSplitter(
    chunk_size=1000, chunk_overlap=100)
rec_char_docs = rec_char_splitter.split_documents(documents)
```

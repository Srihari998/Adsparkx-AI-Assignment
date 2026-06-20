from typing import List, Dict, Any

class ConversationContext:
    def __init__(self, context_window: int = 5):
        self.hist: List[Dict[str, Any]] = []
        self.win = context_window
    
    @property
    def history(self) -> List[Dict[str, Any]]:
        return self.hist

    def add_turn(self, user_msg: str, assistant_msg: str, metadata: Dict[str, Any] = None):
        u, a, m = user_msg, assistant_msg, metadata
        turn = {
            "user": u,
            "assistant": a,
            "metadata": m or {}
        }
        self.hist.append(turn)
        if len(self.hist) > self.win:
            self.hist.pop(0)
            
    def get_context_string(self) -> str:
        t = []
        for x in self.hist:
            t.append(f"Customer: {x['user']}")
            t.append(f"Support Agent: {x['assistant']}")
        return "\n".join(t)

    def get_last_n_sentiment(self, n: int) -> List[str]:
        s = []
        for x in reversed(self.hist):
            val = x.get("metadata", {}).get("sentiment")
            if val:
                s.append(val)
            if len(s) >= n:
                break
        return s

    def get_last_n_user_messages(self, n: int) -> List[str]:
        m = []
        for x in reversed(self.hist):
            m.append(x["user"])
            if len(m) >= n:
                break
        return m

    def clear(self):
        self.hist = []


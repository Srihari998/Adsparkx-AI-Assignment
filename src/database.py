import sqlite3
import json
from datetime import datetime
from typing import List, Dict, Any
from src.config import DB_PATH

def init_db():
    conn = sqlite3.connect(DB_PATH)
    cur = conn.cursor()
    cur.execute('''
        CREATE TABLE IF NOT EXISTS sessions (
            session_id TEXT PRIMARY KEY,
            created_at TEXT NOT NULL,
            last_active TEXT NOT NULL,
            escalated INTEGER DEFAULT 0,
            persona TEXT,
            topic TEXT
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS messages (
            message_id INTEGER PRIMARY KEY AUTOINCREMENT,
            session_id TEXT NOT NULL,
            role TEXT NOT NULL,
            content TEXT NOT NULL,
            timestamp TEXT NOT NULL,
            persona TEXT,
            sentiment TEXT,
            confidence REAL,
            retrieved_docs TEXT,
            escalated INTEGER DEFAULT 0,
            frustration_score REAL DEFAULT 0.0,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        )
    ''')
    cur.execute('''
        CREATE TABLE IF NOT EXISTS feedback (
            feedback_id INTEGER PRIMARY KEY AUTOINCREMENT,
            message_id INTEGER,
            session_id TEXT NOT NULL,
            rating TEXT NOT NULL,
            comment TEXT,
            timestamp TEXT NOT NULL,
            FOREIGN KEY (session_id) REFERENCES sessions(session_id)
        )
    ''')
    conn.commit()
    conn.close()

class DatabaseManager:
    def __init__(self):
        init_db()
        
    def _conn(self):
        return sqlite3.connect(DB_PATH)

    def create_session(self, session_id: str, persona: str = None) -> bool:
        sid, p = session_id, persona
        conn = self._conn()
        cur = conn.cursor()
        t = datetime.now().isoformat()
        try:
            cur.execute('''
                INSERT OR IGNORE INTO sessions (session_id, created_at, last_active, escalated, persona)
                VALUES (?, ?, ?, 0, ?)
            ''', (sid, t, t, p))
            conn.commit()
            return True
        except Exception:
            return False
        finally:
            conn.close()

    def update_session_status(self, session_id: str, escalated: bool, persona: str = None, topic: str = None):
        sid, esc, p, top = session_id, escalated, persona, topic
        conn = self._conn()
        cur = conn.cursor()
        t = datetime.now().isoformat()
        try:
            up = ["last_active = ?"]
            params = [t]
            up.append("escalated = ?")
            params.append(1 if esc else 0)
            if p:
                up.append("persona = ?")
                params.append(p)
            if top:
                up.append("topic = ?")
                params.append(top)
            params.append(sid)
            q = f"UPDATE sessions SET {', '.join(up)} WHERE session_id = ?"
            cur.execute(q, tuple(params))
            conn.commit()
        except Exception:
            pass
        finally:
            conn.close()

    def log_message(self, session_id: str, role: str, content: str, 
                    persona: str = None, sentiment: str = None, 
                    confidence: float = None, retrieved_docs: List[Dict[str, Any]] = None,
                    escalated: bool = False, frustration_score: float = 0.0) -> int:
        sid, r, c, p, sent, conf, docs, esc, f_score = session_id, role, content, persona, sentiment, confidence, retrieved_docs, escalated, frustration_score
        conn = self._conn()
        cur = conn.cursor()
        t = datetime.now().isoformat()
        self.create_session(sid, p)
        js = json.dumps(docs) if docs else None
        ev = 1 if esc else 0
        try:
            cur.execute('''
                INSERT INTO messages (session_id, role, content, timestamp, persona, sentiment, confidence, retrieved_docs, escalated, frustration_score)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            ''', (sid, r, c, t, p, sent, conf, js, ev, f_score))
            mid = cur.lastrowid
            cur.execute('UPDATE sessions SET last_active = ? WHERE session_id = ?', (t, sid))
            if esc:
                cur.execute('UPDATE sessions SET escalated = 1 WHERE session_id = ?', (sid,))
            conn.commit()
            return mid
        except Exception as e:
            print(f"Db log error: {e}")
            return -1
        finally:
            conn.close()

    def add_feedback(self, message_id: int, session_id: str, rating: str, comment: str = None):
        mid, sid, rat, comm = message_id, session_id, rating, comment
        conn = self._conn()
        cur = conn.cursor()
        t = datetime.now().isoformat()
        try:
            cur.execute('''
                INSERT INTO feedback (message_id, session_id, rating, comment, timestamp)
                VALUES (?, ?, ?, ?, ?)
            ''', (mid, sid, rat, comm, t))
            conn.commit()
        except Exception:
            pass
        finally:
            conn.close()

    def get_session_history(self, session_id: str) -> List[Dict[str, Any]]:
        sid = session_id
        conn = self._conn()
        cur = conn.cursor()
        try:
            cur.execute('''
                SELECT message_id, role, content, timestamp, persona, sentiment, confidence, retrieved_docs, escalated, frustration_score
                FROM messages
                WHERE session_id = ?
                ORDER BY message_id ASC
            ''', (sid,))
            rows = cur.fetchall()
            h = []
            for r in rows:
                h.append({
                    "message_id": r[0],
                    "role": r[1],
                    "content": r[2],
                    "timestamp": r[3],
                    "persona": r[4],
                    "sentiment": r[5],
                    "confidence": r[6],
                    "retrieved_docs": json.loads(r[7]) if r[7] else [],
                    "escalated": bool(r[8]),
                    "frustration_score": r[9]
                })
            return h
        except Exception:
            return []
        finally:
            conn.close()

    def get_analytics(self) -> Dict[str, Any]:
        conn = self._conn()
        cur = conn.cursor()
        out = {
            "total_sessions": 0,
            "escalation_rate": 0.0,
            "sentiment_distribution": {"Positive": 0, "Neutral": 0, "Negative": 0},
            "persona_distribution": {"Technical Expert": 0, "Frustrated User": 0, "Business Executive": 0},
            "feedback_scores": {"thumbs_up": 0, "thumbs_down": 0},
            "escalated_count": 0,
            "resolved_count": 0
        }
        try:
            cur.execute('SELECT COUNT(*), SUM(escalated) FROM sessions')
            row = cur.fetchone()
            if row and row[0]:
                out["total_sessions"] = row[0]
                out["escalated_count"] = row[1] or 0
                out["resolved_count"] = row[0] - out["escalated_count"]
                out["escalation_rate"] = round(out["escalated_count"] / row[0], 2)
            
            cur.execute("SELECT sentiment, COUNT(*) FROM messages WHERE role = 'user' GROUP BY sentiment")
            for r in cur.fetchall():
                if r[0] in out["sentiment_distribution"]:
                    out["sentiment_distribution"][r[0]] = r[1]
                    
            cur.execute("SELECT persona, COUNT(*) FROM messages WHERE role = 'user' AND persona IS NOT NULL GROUP BY persona")
            for r in cur.fetchall():
                if r[0] in out["persona_distribution"]:
                    out["persona_distribution"][r[0]] = r[1]
            
            cur.execute("SELECT rating, COUNT(*) FROM feedback GROUP BY rating")
            for r in cur.fetchall():
                if r[0] in out["feedback_scores"]:
                    out["feedback_scores"][r[0]] = r[1]
        except Exception:
            pass
        finally:
            conn.close()
        return out


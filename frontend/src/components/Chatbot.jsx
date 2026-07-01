import { useState, useRef, useEffect } from 'react'

const API_BASE = 'http://localhost:8000'
const DEFAULT_CUSTOMER_ID = 'C00001'

/* ── Suggestion chips ── */
const SUGGESTIONS = [
  { label: '💰 Account Balance',    text: 'What is my current account balance?' },
  { label: '📋 Recent Transactions', text: 'Show my 5 most recent transactions.' },
  { label: '💳 My Cards',           text: 'What cards are linked to my account?' },
  { label: '🏦 My Loans',           text: 'Do I have any active loans?' },
  { label: '📄 Inoperative Policy', text: 'What is the policy for inoperative accounts?' },
  { label: '🔐 Cheque Dishonour',   text: 'What happens when a cheque is dishonoured?' },
]

/* ── Intent Badge ── */
function IntentBadge({ intent }) {
  if (!intent) return null
  const isAccount = intent === 'account_inquiry'
  return (
    <span style={{
      display: 'inline-flex', alignItems: 'center', gap: 4,
      fontSize: 11, fontWeight: 600, padding: '2px 8px',
      borderRadius: 'var(--radius-full)',
      background: isAccount ? 'rgba(52,211,153,0.12)' : 'rgba(79,142,247,0.12)',
      border: `1px solid ${isAccount ? 'rgba(52,211,153,0.3)' : 'rgba(79,142,247,0.3)'}`,
      color: isAccount ? 'var(--accent-green)' : 'var(--accent-blue)',
    }}>
      {isAccount ? '🗄️ DB Lookup' : '📚 Policy RAG'}
    </span>
  )
}

/* ── Typing Indicator ── */
function TypingDots() {
  return (
    <div style={{ display: 'flex', gap: 5, alignItems: 'center', padding: '12px 16px' }}>
      {[0, 1, 2].map(i => (
        <div key={i} style={{
          width: 8, height: 8, borderRadius: '50%',
          background: 'var(--accent-blue)',
          animation: `dotBounce 1.2s ease ${i * 0.2}s infinite`
        }} />
      ))}
    </div>
  )
}

/* ── Profile Sidebar ── */
function ProfileSidebar({ profile, loading }) {
  const StatRow = ({ label, value, accent }) => (
    <div style={{
      display: 'flex', flexDirection: 'column', gap: 2,
      padding: '10px 14px',
      background: 'rgba(79,142,247,0.05)',
      borderRadius: 'var(--radius-sm)',
      border: '1px solid var(--border-subtle)',
    }}>
      <span style={{ fontSize: 11, color: 'var(--text-muted)', textTransform: 'uppercase', letterSpacing: '0.06em' }}>{label}</span>
      <span style={{ fontSize: 13, fontWeight: 600, color: accent || 'var(--text-primary)' }}>{value || '—'}</span>
    </div>
  )

  return (
    <aside style={{
      width: 270, flexShrink: 0,
      display: 'flex', flexDirection: 'column', gap: 16,
      padding: 20,
      background: 'var(--bg-card)',
      backdropFilter: 'blur(20px)',
      borderRight: '1px solid var(--border-glass)',
      overflowY: 'auto',
    }}>
      {/* Bank Logo / Header */}
      <div style={{ display: 'flex', alignItems: 'center', gap: 10, paddingBottom: 16, borderBottom: '1px solid var(--border-subtle)' }}>
        <div style={{
          width: 40, height: 40, borderRadius: 'var(--radius-md)',
          background: 'var(--gradient-gold)',
          display: 'flex', alignItems: 'center', justifyContent: 'center',
          fontSize: 20, boxShadow: 'var(--shadow-glow-gold)',
        }}>🏦</div>
        <div>
          <div style={{ fontFamily: 'var(--font-display)', fontSize: 14, fontWeight: 700, color: 'var(--accent-gold)' }}>Bank of Baroda</div>
          <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>AI Assistant</div>
        </div>
      </div>

      {/* Customer Profile */}
      {loading ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {[...Array(5)].map((_, i) => (
            <div key={i} style={{
              height: 52, borderRadius: 'var(--radius-sm)',
              background: 'linear-gradient(90deg, rgba(79,142,247,0.07) 25%, rgba(79,142,247,0.14) 50%, rgba(79,142,247,0.07) 75%)',
              backgroundSize: '200% 100%',
              animation: 'shimmer 1.5s infinite',
            }} />
          ))}
        </div>
      ) : profile ? (
        <div style={{ display: 'flex', flexDirection: 'column', gap: 8 }}>
          {/* Avatar */}
          <div style={{ display: 'flex', alignItems: 'center', gap: 12, marginBottom: 8 }}>
            <div style={{
              width: 48, height: 48, borderRadius: '50%',
              background: 'var(--gradient-primary)',
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              fontSize: 20, fontWeight: 700, color: '#fff',
              boxShadow: 'var(--shadow-glow-blue)',
            }}>
              {profile.first_name?.[0]}{profile.last_name?.[0]}
            </div>
            <div>
              <div style={{ fontWeight: 600, fontSize: 14 }}>{profile.first_name} {profile.last_name}</div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>ID: {profile.customer_id}</div>
            </div>
          </div>

          <StatRow label="Account Number" value={profile.account_number} />
          <StatRow label="Account Type"   value={profile.account_type} />
          <StatRow label="Available Balance"
            value={profile.available_balance != null
              ? `₹ ${Number(profile.available_balance).toLocaleString('en-IN', { minimumFractionDigits: 2 })}`
              : null}
            accent="var(--accent-green)"
          />
          <StatRow label="KYC Status" value={profile.kyc_status}
            accent={profile.kyc_status === 'VERIFIED' ? 'var(--accent-green)' : 'var(--accent-gold)'}
          />
          <StatRow label="Email"  value={profile.email} />
          <StatRow label="Phone"  value={profile.phone} />
        </div>
      ) : (
        <div style={{ color: 'var(--text-muted)', fontSize: 13, textAlign: 'center', padding: 20 }}>
          Profile unavailable
        </div>
      )}

      {/* DB Status indicator */}
      <div style={{ marginTop: 'auto', paddingTop: 16, borderTop: '1px solid var(--border-subtle)' }}>
        <div style={{ fontSize: 11, color: 'var(--text-muted)', marginBottom: 8 }}>Data Sources</div>
        <div style={{ display: 'flex', flexDirection: 'column', gap: 6 }}>
          <DbStatusChip label="MongoDB" color="var(--accent-green)" />
          <DbStatusChip label="ChromaDB (Policies)" color="var(--accent-blue)" />
          <DbStatusChip label="Gemini 2.5 Flash" color="var(--accent-teal)" />
        </div>
      </div>
    </aside>
  )
}

function DbStatusChip({ label, color }) {
  return (
    <div style={{
      display: 'flex', alignItems: 'center', gap: 7,
      fontSize: 11, color: 'var(--text-secondary)',
    }}>
      <div style={{ width: 7, height: 7, borderRadius: '50%', background: color, boxShadow: `0 0 6px ${color}` }} />
      {label}
    </div>
  )
}

/* ── Message Bubble ── */
function MessageBubble({ msg }) {
  const isUser = msg.role === 'user'
  return (
    <div style={{
      display: 'flex',
      flexDirection: isUser ? 'row-reverse' : 'row',
      gap: 10,
      alignItems: 'flex-start',
      animation: 'fadeInUp 0.35s ease forwards',
    }}>
      {/* Avatar */}
      <div style={{
        width: 32, height: 32, borderRadius: '50%', flexShrink: 0,
        background: isUser ? 'var(--gradient-primary)' : 'var(--gradient-gold)',
        display: 'flex', alignItems: 'center', justifyContent: 'center',
        fontSize: 14,
        boxShadow: isUser ? 'var(--shadow-glow-blue)' : 'var(--shadow-glow-gold)',
      }}>
        {isUser ? '👤' : '🤖'}
      </div>

      {/* Content */}
      <div style={{ maxWidth: '72%', display: 'flex', flexDirection: 'column', gap: 4, alignItems: isUser ? 'flex-end' : 'flex-start' }}>
        {/* Intent badge for bot messages */}
        {!isUser && msg.intent && <IntentBadge intent={msg.intent} />}

        {/* Bubble */}
        <div style={{
          padding: '12px 16px',
          borderRadius: isUser
            ? 'var(--radius-lg) var(--radius-lg) 4px var(--radius-lg)'
            : 'var(--radius-lg) var(--radius-lg) var(--radius-lg) 4px',
          background: isUser
            ? 'var(--gradient-primary)'
            : 'var(--bg-card)',
          border: isUser ? 'none' : '1px solid var(--border-glass)',
          backdropFilter: 'blur(12px)',
          color: isUser ? '#fff' : 'var(--text-primary)',
          fontSize: 14,
          lineHeight: 1.65,
          whiteSpace: 'pre-wrap',
          wordBreak: 'break-word',
          boxShadow: isUser ? 'var(--shadow-glow-blue)' : 'var(--shadow-card)',
        }}>
          {msg.text}
        </div>

        {/* Sources */}
        {!isUser && msg.sources?.length > 0 && (
          <div style={{ display: 'flex', flexWrap: 'wrap', gap: 4 }}>
            {msg.sources.map((src, i) => (
              <span key={i} style={{
                fontSize: 10, padding: '2px 7px',
                borderRadius: 'var(--radius-full)',
                background: 'rgba(79,142,247,0.08)',
                border: '1px solid rgba(79,142,247,0.2)',
                color: 'var(--text-secondary)',
              }}>
                📎 {src.length > 35 ? src.slice(0, 35) + '…' : src}
              </span>
            ))}
          </div>
        )}

        {/* Timestamp */}
        <div style={{ fontSize: 10, color: 'var(--text-muted)' }}>
          {new Date(msg.ts).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })}
        </div>
      </div>
    </div>
  )
}

/* ── Main Chatbot Component ── */
export default function Chatbot() {
  const [messages, setMessages]   = useState([{
    id: 0, role: 'bot',
    text: 'Welcome to Bank of Baroda! 👋\n\nI can help you with your account information, recent transactions, card details, and answer questions about our banking policies.\n\nHow can I assist you today?',
    intent: null, sources: [], ts: Date.now(),
  }])
  const [input, setInput]         = useState('')
  const [loading, setLoading]     = useState(false)
  const [profile, setProfile]     = useState(null)
  const [profileLoading, setProfileLoading] = useState(true)
  const bottomRef                 = useRef(null)
  const inputRef                  = useRef(null)
  const customerId                = DEFAULT_CUSTOMER_ID

  /* Fetch sidebar profile on mount */
  useEffect(() => {
    fetch(`${API_BASE}/api/customer/${customerId}`)
      .then(r => r.ok ? r.json() : null)
      .then(data => { setProfile(data); setProfileLoading(false) })
      .catch(() => setProfileLoading(false))
  }, [customerId])

  /* Auto-scroll */
  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages, loading])

  const sendMessage = async (text) => {
    if (!text.trim() || loading) return
    const userMsg = { id: Date.now(), role: 'user', text: text.trim(), ts: Date.now() }
    setMessages(prev => [...prev, userMsg])
    setInput('')
    setLoading(true)

    try {
      const res = await fetch(`${API_BASE}/api/chat`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ question: text.trim(), customer_id: customerId }),
      })
      const data = await res.json()
      setMessages(prev => [...prev, {
        id: Date.now() + 1, role: 'bot',
        text: data.response || 'I could not generate a response. Please try again.',
        intent: data.intent,
        sources: data.sources || [],
        ts: Date.now(),
      }])
    } catch {
      setMessages(prev => [...prev, {
        id: Date.now() + 1, role: 'bot',
        text: '⚠️ Could not reach the server. Please ensure the backend is running on port 8000.',
        intent: null, sources: [], ts: Date.now(),
      }])
    } finally {
      setLoading(false)
      inputRef.current?.focus()
    }
  }

  const handleKeyDown = e => {
    if (e.key === 'Enter' && !e.shiftKey) {
      e.preventDefault()
      sendMessage(input)
    }
  }

  return (
    <div style={{ display: 'flex', height: '100vh', overflow: 'hidden' }}>
      {/* Sidebar */}
      <ProfileSidebar profile={profile} loading={profileLoading} />

      {/* Chat Area */}
      <div style={{ flex: 1, display: 'flex', flexDirection: 'column', overflow: 'hidden' }}>

        {/* Header */}
        <header style={{
          display: 'flex', alignItems: 'center', justifyContent: 'space-between',
          padding: '14px 24px',
          background: 'var(--bg-glass)',
          backdropFilter: 'blur(20px)',
          borderBottom: '1px solid var(--border-glass)',
          flexShrink: 0,
        }}>
          <div style={{ display: 'flex', alignItems: 'center', gap: 12 }}>
            <div style={{
              width: 10, height: 10, borderRadius: '50%',
              background: 'var(--accent-green)',
              boxShadow: '0 0 8px var(--accent-green)',
              animation: 'pulse 2s infinite',
            }} />
            <div>
              <div style={{ fontFamily: 'var(--font-display)', fontWeight: 700, fontSize: 16 }}>BoB AI Assistant</div>
              <div style={{ fontSize: 11, color: 'var(--text-muted)' }}>Powered by LangGraph · Gemini 2.5 Flash</div>
            </div>
          </div>
          <div style={{
            padding: '4px 12px', borderRadius: 'var(--radius-full)',
            background: 'rgba(52,211,153,0.1)', border: '1px solid rgba(52,211,153,0.25)',
            fontSize: 11, color: 'var(--accent-green)', fontWeight: 600,
          }}>
            ● Online
          </div>
        </header>

        {/* Message Timeline */}
        <div style={{
          flex: 1, overflowY: 'auto', padding: '24px',
          display: 'flex', flexDirection: 'column', gap: 20,
        }}>
          {messages.map(msg => <MessageBubble key={msg.id} msg={msg} />)}
          {loading && (
            <div style={{ display: 'flex', alignItems: 'flex-start', gap: 10, animation: 'fadeIn 0.3s ease' }}>
              <div style={{
                width: 32, height: 32, borderRadius: '50%',
                background: 'var(--gradient-gold)',
                display: 'flex', alignItems: 'center', justifyContent: 'center',
                fontSize: 14, boxShadow: 'var(--shadow-glow-gold)',
              }}>🤖</div>
              <div className="glass-card" style={{ borderRadius: 'var(--radius-lg) var(--radius-lg) var(--radius-lg) 4px' }}>
                <TypingDots />
              </div>
            </div>
          )}
          <div ref={bottomRef} />
        </div>

        {/* Suggestions */}
        {messages.length < 3 && (
          <div style={{
            padding: '0 24px 12px',
            display: 'flex', flexWrap: 'wrap', gap: 8,
          }}>
            {SUGGESTIONS.map((s, i) => (
              <button key={i} onClick={() => sendMessage(s.text)} style={{
                padding: '6px 14px',
                borderRadius: 'var(--radius-full)',
                background: 'var(--bg-card)',
                border: '1px solid var(--border-glass)',
                color: 'var(--text-secondary)',
                fontSize: 12, cursor: 'pointer', fontFamily: 'var(--font-body)',
                transition: 'var(--transition-smooth)',
                backdropFilter: 'blur(12px)',
              }}
                onMouseEnter={e => { e.target.style.background = 'rgba(79,142,247,0.12)'; e.target.style.color = 'var(--accent-blue)'; e.target.style.borderColor = 'rgba(79,142,247,0.3)' }}
                onMouseLeave={e => { e.target.style.background = 'var(--bg-card)'; e.target.style.color = 'var(--text-secondary)'; e.target.style.borderColor = 'var(--border-glass)' }}
              >
                {s.label}
              </button>
            ))}
          </div>
        )}

        {/* Input Bar */}
        <div style={{
          padding: '16px 24px',
          background: 'var(--bg-glass)',
          backdropFilter: 'blur(20px)',
          borderTop: '1px solid var(--border-glass)',
          display: 'flex', gap: 12, alignItems: 'flex-end',
          flexShrink: 0,
        }}>
          <textarea
            ref={inputRef}
            value={input}
            onChange={e => setInput(e.target.value)}
            onKeyDown={handleKeyDown}
            placeholder="Ask about your account, transactions, or bank policies…"
            rows={1}
            style={{
              flex: 1, resize: 'none',
              background: 'var(--bg-input)',
              border: '1px solid var(--border-glass)',
              borderRadius: 'var(--radius-lg)',
              padding: '12px 16px',
              color: 'var(--text-primary)',
              fontSize: 14, fontFamily: 'var(--font-body)',
              lineHeight: 1.5,
              outline: 'none',
              maxHeight: 120, overflowY: 'auto',
              transition: 'border-color var(--transition-fast)',
            }}
            onFocus={e => e.target.style.borderColor = 'rgba(79,142,247,0.5)'}
            onBlur={e => e.target.style.borderColor = 'var(--border-glass)'}
          />
          <button
            onClick={() => sendMessage(input)}
            disabled={loading || !input.trim()}
            style={{
              width: 44, height: 44, borderRadius: 'var(--radius-md)',
              background: (loading || !input.trim()) ? 'rgba(79,142,247,0.2)' : 'var(--gradient-primary)',
              border: 'none', cursor: (loading || !input.trim()) ? 'default' : 'pointer',
              color: '#fff', fontSize: 18,
              display: 'flex', alignItems: 'center', justifyContent: 'center',
              transition: 'var(--transition-smooth)',
              boxShadow: (loading || !input.trim()) ? 'none' : 'var(--shadow-glow-blue)',
              flexShrink: 0,
            }}
          >
            {loading
              ? <div style={{ width: 18, height: 18, border: '2px solid rgba(255,255,255,0.3)', borderTopColor: '#fff', borderRadius: '50%', animation: 'spin 0.8s linear infinite' }} />
              : '↑'
            }
          </button>
        </div>
      </div>
    </div>
  )
}

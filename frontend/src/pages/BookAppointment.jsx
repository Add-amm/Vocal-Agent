import { useState, useRef, useEffect } from 'react'

const AGENT_API = 'http://localhost:8000'

function parseJwt(token) {
  try { return JSON.parse(atob(token.split('.')[1])) } catch { return null }
}

export default function BookAppointment() {
  const [sessionId, setSessionId] = useState(null)
  const [messages, setMessages] = useState([])
  const [isListening, setIsListening] = useState(false)
  const [isLoading, setIsLoading] = useState(false)
  const [callActive, setCallActive] = useState(false)
  const [callEnded, setCallEnded] = useState(false)
  const [error, setError] = useState(null)

  const mediaRecorderRef = useRef(null)
  const chunksRef = useRef([])
  const audioRef = useRef(new Audio())
  const messagesEndRef = useRef(null)

  const token = localStorage.getItem('token')
  const jwtPayload = token ? parseJwt(token) : null
  const patientName = jwtPayload?.nom_complet || jwtPayload?.name || null
  const patientPhone = jwtPayload?.phone_num || jwtPayload?.phone || null

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: 'smooth' })
  }, [messages])

  const addMessage = (role, text) =>
    setMessages(prev => [...prev, { role, text, ts: Date.now() }])

  const playAudio = (url) => {
    audioRef.current.src = url
    audioRef.current.play().catch(() => {})
  }

  const startCall = async () => {
    setError(null)
    setIsLoading(true)
    setCallEnded(false)
    setMessages([])
    try {
      const body = {}
      if (patientName) body.patient_name = patientName
      if (patientPhone) body.patient_phone = patientPhone

      const res = await fetch(`${AGENT_API}/start-call`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(body),
      })
      if (!res.ok) throw new Error(`Erreur démarrage session (${res.status})`)
      const data = await res.json()
      setSessionId(data.session_id)
      setCallActive(true)
      addMessage('agent', data.text_response)
      playAudio(`${AGENT_API}${data.audio_url}`)
    } catch (err) {
      setError(`Impossible de joindre l'agent : ${err.message}`)
    } finally {
      setIsLoading(false)
    }
  }

  const startRecording = async () => {
    setError(null)
    try {
      const stream = await navigator.mediaDevices.getUserMedia({ audio: true })
      chunksRef.current = []
      const mr = new MediaRecorder(stream, { mimeType: 'audio/webm' })
      mr.ondataavailable = (e) => { if (e.data.size > 0) chunksRef.current.push(e.data) }
      mr.onstop = () => { stream.getTracks().forEach(t => t.stop()); sendAudio() }
      mediaRecorderRef.current = mr
      mr.start()
      setIsListening(true)
    } catch {
      setError('Microphone inaccessible. Vérifiez les permissions de votre navigateur.')
    }
  }

  const stopRecording = () => {
    if (mediaRecorderRef.current?.state === 'recording') mediaRecorderRef.current.stop()
    setIsListening(false)
  }

  const sendAudio = async () => {
    if (!sessionId || chunksRef.current.length === 0) return
    setIsLoading(true)
    const blob = new Blob(chunksRef.current, { type: 'audio/webm' })
    const formData = new FormData()
    formData.append('audio_file', blob, 'audio.webm')
    try {
      const res = await fetch(`${AGENT_API}/process-voice?session_id=${sessionId}`, {
        method: 'POST',
        body: formData,
      })
      if (!res.ok) throw new Error(`Erreur traitement audio (${res.status})`)
      const data = await res.json()
      addMessage('user', '🎤 (message vocal)')
      addMessage('agent', data.text_response)
      playAudio(`${AGENT_API}${data.audio_url}`)
      if (data.conversation_complete) {
        setCallActive(false)
        setCallEnded(true)
        await endSession()
      }
    } catch (err) {
      setError(`Erreur : ${err.message}`)
    } finally {
      setIsLoading(false)
    }
  }

  const endSession = async () => {
    if (!sessionId) return
    try { await fetch(`${AGENT_API}/session/${sessionId}`, { method: 'DELETE' }) } catch {}
    setSessionId(null)
  }

  const hangUp = async () => {
    if (isListening) stopRecording()
    audioRef.current.pause()
    setCallActive(false)
    setCallEnded(true)
    await endSession()
  }

  const getGreeting = () => {
    const h = new Date().getHours()
    if (h < 12) return 'Good Morning'
    if (h < 18) return 'Good Afternoon'
    return 'Good Evening'
  }

  const ChatBubble = ({ m }) => (
    <div className={`flex gap-3 ${m.role === 'user' ? 'justify-end' : 'justify-start'}`}>
      {m.role === 'agent' && (
        <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center flex-shrink-0">
          <span className="material-symbols-outlined text-on-primary text-sm">smart_toy</span>
        </div>
      )}
      <div className={`max-w-xs px-4 py-3 rounded-2xl text-sm font-medium ${
        m.role === 'user'
          ? 'bg-primary text-on-primary rounded-br-sm'
          : 'bg-surface-container-highest text-on-surface rounded-bl-sm'
      }`}>{m.text}</div>
      {m.role === 'user' && (
        <div className="w-8 h-8 rounded-full bg-secondary-container flex items-center justify-center flex-shrink-0">
          <span className="material-symbols-outlined text-on-secondary-container text-sm">person</span>
        </div>
      )}
    </div>
  )

  return (
    <div className="flex-grow flex flex-col items-center px-6 py-8 gap-8 max-w-3xl w-full mx-auto">

      <div className="text-center space-y-2 w-full">
        <h2 className="text-4xl font-extrabold tracking-tight text-on-surface">
          {getGreeting()}{patientName ? `, ${patientName.split(' ')[0]}` : ''}
        </h2>
        <p className="text-lg text-on-surface-variant font-light">
          Parlez à votre assistant pour prendre un rendez-vous
        </p>
      </div>

      {/* État initial */}
      {!callActive && !callEnded && (
        <div className="flex flex-col items-center gap-6">
          <button onClick={startCall} disabled={isLoading} className="group relative flex items-center justify-center">
            <div className="absolute inset-0 bg-primary-container rounded-full animate-ping opacity-20 scale-150" />
            <div className="absolute inset-0 bg-secondary-container rounded-full opacity-30 scale-125 blur-xl" />
            <div className="relative w-48 h-48 rounded-full bg-gradient-to-br from-primary to-primary-dim flex flex-col items-center justify-center text-on-primary transition-transform duration-500 group-hover:scale-105 group-active:scale-95 shadow-xl">
              {isLoading
                ? <span className="material-symbols-outlined text-5xl animate-spin">progress_activity</span>
                : <span className="material-symbols-outlined text-5xl mb-1" style={{ fontVariationSettings: "'FILL' 1" }}>mic</span>
              }
              <span className="text-sm font-semibold mt-1">{isLoading ? 'Connexion...' : 'Démarrer'}</span>
            </div>
          </button>
          <p className="text-sm text-outline-variant font-medium tracking-widest uppercase">
            Cliquez pour démarrer l'appel
          </p>
        </div>
      )}

      {/* Appel actif */}
      {callActive && (
        <div className="w-full flex flex-col items-center gap-6">
          <div className="w-full bg-surface-container-low rounded-2xl p-6 space-y-4 max-h-80 overflow-y-auto">
            {messages.map((m) => <ChatBubble key={m.ts} m={m} />)}
            {isLoading && (
              <div className="flex gap-3 justify-start">
                <div className="w-8 h-8 rounded-full bg-primary flex items-center justify-center flex-shrink-0">
                  <span className="material-symbols-outlined text-on-primary text-sm">smart_toy</span>
                </div>
                <div className="bg-surface-container-highest px-4 py-3 rounded-2xl rounded-bl-sm flex gap-1 items-center">
                  <span className="w-2 h-2 bg-outline-variant rounded-full animate-bounce" style={{ animationDelay: '0ms' }} />
                  <span className="w-2 h-2 bg-outline-variant rounded-full animate-bounce" style={{ animationDelay: '150ms' }} />
                  <span className="w-2 h-2 bg-outline-variant rounded-full animate-bounce" style={{ animationDelay: '300ms' }} />
                </div>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          <div className="flex items-center gap-6">
            <button
              onMouseDown={startRecording}
              onMouseUp={stopRecording}
              onTouchStart={startRecording}
              onTouchEnd={stopRecording}
              disabled={isLoading}
              className={`w-20 h-20 rounded-full flex flex-col items-center justify-center gap-1 transition-all shadow-lg active:scale-95 select-none ${
                isListening ? 'bg-error text-on-error scale-110' : 'bg-primary text-on-primary hover:opacity-90'
              }`}
            >
              <span className="material-symbols-outlined text-3xl" style={{ fontVariationSettings: "'FILL' 1" }}>
                {isListening ? 'mic' : 'mic_none'}
              </span>
              <span className="text-xs font-bold">{isListening ? 'Relâcher' : 'Tenir'}</span>
            </button>

            <button
              onClick={hangUp}
              className="w-16 h-16 rounded-full bg-error text-on-error flex items-center justify-center shadow-lg hover:opacity-90 active:scale-95 transition-all"
            >
              <span className="material-symbols-outlined text-2xl">call_end</span>
            </button>
          </div>

          <p className="text-xs text-outline-variant">
            {isListening ? '🔴 Enregistrement... relâchez pour envoyer' : 'Maintenez le bouton micro pour parler'}
          </p>
        </div>
      )}

      {/* Appel terminé */}
      {callEnded && (
        <div className="w-full flex flex-col items-center gap-6">
          {messages.length > 0 && (
            <div className="w-full bg-surface-container-low rounded-2xl p-6 space-y-4 max-h-72 overflow-y-auto">
              {messages.map((m) => <ChatBubble key={m.ts} m={m} />)}
            </div>
          )}
          <div className="text-center space-y-2">
            <div className="w-16 h-16 rounded-full bg-secondary-container flex items-center justify-center mx-auto">
              <span className="material-symbols-outlined text-on-secondary-container text-3xl">check_circle</span>
            </div>
            <p className="text-lg font-bold text-on-surface">Appel terminé</p>
            <p className="text-sm text-on-surface-variant">Votre rendez-vous a été traité par l'assistant.</p>
          </div>
          <button
            onClick={startCall}
            disabled={isLoading}
            className="bg-primary text-on-primary px-8 py-4 rounded-2xl font-semibold hover:opacity-90 active:scale-95 transition-all flex items-center gap-2"
          >
            <span className="material-symbols-outlined">refresh</span>
            Nouvel appel
          </button>
        </div>
      )}

      {error && (
        <div className="w-full bg-error-container text-on-error-container rounded-xl px-5 py-4 flex items-start gap-3">
          <span className="material-symbols-outlined flex-shrink-0">error</span>
          <p className="text-sm font-medium">{error}</p>
        </div>
      )}
    </div>
  )
}

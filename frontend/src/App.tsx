import { useCallback, useEffect, useMemo, useRef, useState } from 'react'
import type { ReactNode } from 'react'
import ReactMarkdown from 'react-markdown'
import {
  Activity, ArrowDownToLine, ArrowRight, BarChart3, Check, CheckCircle2,
  ChevronDown, CircleAlert, Clock3, FileText, HelpCircle, Layers3,
  LoaderCircle, Moon, Play, RotateCcw, Search, ShieldCheck, Sun, Upload,
  Wrench, X, Zap,
} from 'lucide-react'
type Position = {
  symbol: string
  sector: string
  quantity: number
  purchase_price: number
  total_invested: number
  purchase_date: string
  currency?: string
}

type PortfolioSummary = {
  position_count: number
  total_invested: number | null
  sector_weights: Record<string, number>
  concentration: number | null
}

type PortfolioFile = {
  name: string
  positions: Position[]
  summary: PortfolioSummary
  errors: string[]
}

type MarketQuote = {
  symbol: string
  price?: number
  currency?: string
  source?: string
  source_url?: string
  is_mock?: boolean
  error?: string
}

type Insight = { title: string; summary: string; url: string; published_date?: string }
type AnalysisResult = {
  portfolio?: Position[]
  portfolio_summary?: PortfolioSummary
  market_data?: MarketQuote[]
  market_insights?: Insight[]
  report?: string
  errors?: string[]
}
type TimelineEntry = { id: number; message: string; elapsed: number }
type QueryMode = 'report' | 'market' | 'custom'
type AgentKey = 'read_portfolio_agent' | 'search_agent' | 'doc_writer_agent'
type AgentStatus = 'waiting' | 'running' | 'completed'
type AnalyzeRequest = {
  portfolio_file?: string
  positions?: Position[]
  query: string
  mock_mode: boolean
}

const AGENTS: { id: AgentKey; title: string; short: string; detail: string; icon: typeof Layers3 }[] = [
  { id: 'read_portfolio_agent', title: 'Read portfolio agent', short: 'Read portfolio', detail: 'Lecture · résumé', icon: Layers3 },
  { id: 'search_agent', title: 'Search agent', short: 'Market research', detail: 'Tavily · cours de marché', icon: Search },
  { id: 'doc_writer_agent', title: 'Doc writer agent', short: 'Rapport', detail: 'Rédaction · vérification', icon: FileText },
]
const COLORS = ['#4169d8', '#35a37d', '#a379df', '#e7a14a', '#db7187', '#48a4b8']
const API = ''

function money(value: number | null | undefined, currency = 'USD') {
  if (value == null || !Number.isFinite(value)) return '—'
  return new Intl.NumberFormat('fr-FR', {
    style: 'currency', currency: currency || 'USD', maximumFractionDigits: 2,
  }).format(value)
}

function summarize(positions: Position[]): PortfolioSummary {
  const currencies = new Set(positions.map((position) => position.currency?.trim().toUpperCase()))
  const sameCurrency = currencies.size <= 1 && !currencies.has(undefined) && !currencies.has('')
  if (!sameCurrency) {
    return { position_count: positions.length, total_invested: null, sector_weights: {}, concentration: null }
  }
  const total = positions.reduce((sum, position) => sum + position.total_invested, 0)
  if (!Number.isFinite(total)) {
    return { position_count: positions.length, total_invested: null, sector_weights: {}, concentration: null }
  }
  const sectors = new Map<string, number>()
  positions.forEach((position) => sectors.set(position.sector, (sectors.get(position.sector) ?? 0) + position.total_invested))
  const sectorWeights = Object.fromEntries([...sectors.entries()]
    .sort((a, b) => b[1] - a[1])
    .map(([sector, amount]) => [sector, total ? Number((amount / total * 100).toFixed(2)) : 0]))
  return {
    position_count: positions.length,
    total_invested: Number(total.toFixed(2)),
    sector_weights: sectorWeights,
    concentration: Math.max(0, ...Object.values(sectorWeights)),
  }
}

function parseSseFrame(frame: string): Record<string, unknown> | null {
  const data = frame.split('\n').find((line) => line.startsWith('data:'))
  if (!data) return null
  try { return JSON.parse(data.slice(5).trim()) as Record<string, unknown> } catch { return null }
}

function App() {
  const [portfolios, setPortfolios] = useState<PortfolioFile[]>([])
  const [selectedName, setSelectedName] = useState('')
  const [uploadedPositions, setUploadedPositions] = useState<Position[] | null>(null)
  const [uploadName, setUploadName] = useState('')
  const [uploadError, setUploadError] = useState('')
  const [queryMode, setQueryMode] = useState<QueryMode>('report')
  const [query, setQuery] = useState('Analyze diversification and risk')
  const [mockMode, setMockMode] = useState(true)
  const [darkMode, setDarkMode] = useState(false)
  const [activeTab, setActiveTab] = useState<'live' | 'report'>('live')
  const [statuses, setStatuses] = useState<Record<AgentKey, AgentStatus>>({
    read_portfolio_agent: 'waiting', search_agent: 'waiting', doc_writer_agent: 'waiting',
  })
  const [timeline, setTimeline] = useState<TimelineEntry[]>([])
  const [result, setResult] = useState<AnalysisResult | null>(null)
  const [running, setRunning] = useState(false)
  const [apiOnline, setApiOnline] = useState(false)
  const [error, setError] = useState('')
  const [decisionsOnly, setDecisionsOnly] = useState(false)
  const [elapsed, setElapsed] = useState(0)
  const abortRef = useRef<AbortController | null>(null)
  const requestRef = useRef<AnalyzeRequest | null>(null)
  const timelineId = useRef(0)

  useEffect(() => {
    let active = true
    fetch(`${API}/api/portfolios`)
      .then(async (response) => {
        if (!response.ok) throw new Error('API indisponible')
        return response.json() as Promise<{ portfolios: PortfolioFile[] }>
      })
      .then(({ portfolios: items }) => {
        if (!active) return
        setPortfolios(items)
        setSelectedName(items[0]?.name ?? '')
        setApiOnline(true)
      })
      .catch(() => { if (active) setApiOnline(false) })
    return () => { active = false; abortRef.current?.abort() }
  }, [])

  const selectedPortfolio = portfolios.find((portfolio) => portfolio.name === selectedName)
  const positions = result?.portfolio ?? uploadedPositions ?? selectedPortfolio?.positions ?? []
  const summary = result?.portfolio_summary ?? (uploadedPositions ? summarize(uploadedPositions) : selectedPortfolio?.summary) ?? summarize(positions)
  const quotes = result?.market_data ?? []
  const news = (result?.market_insights ?? []).filter((item) => item.url)
  const sectorData = useMemo(() => Object.entries(summary.sector_weights ?? {})
    .map(([name, weight]) => ({ name, weight })), [summary.sector_weights])
  const filteredTimeline = decisionsOnly
    ? timeline.filter((item) => /valid|superviseur|terminé|validation|rapport/i.test(item.message))
    : timeline

  const addTimeline = useCallback((message: string, seconds: number) => {
    const id = timelineId.current + 1
    timelineId.current = id
    setTimeline((current) => [...current, { id, message, elapsed: seconds }])
  }, [])

  const runAnalysis = useCallback(async (request: AnalyzeRequest) => {
    if (running) return
    requestRef.current = request
    abortRef.current?.abort()
    const controller = new AbortController()
    abortRef.current = controller
    setRunning(true)
    setError('')
    setResult(null)
    setActiveTab('live')
    setElapsed(0)
    setTimeline([])
    timelineId.current = 0
    setStatuses({
      read_portfolio_agent: 'running', search_agent: 'waiting', doc_writer_agent: 'waiting',
    })
    addTimeline('Le superviseur prépare les agents et vérifie la source du portefeuille.', 0)
    const started = performance.now()
    try {
      const response = await fetch(`${API}/api/analyze`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(request),
        signal: controller.signal,
      })
      if (!response.ok) {
        const body = await response.json() as { detail?: string }
        throw new Error(body.detail ?? `Erreur API (${response.status})`)
      }
      if (!response.body) throw new Error('Le flux d’analyse est indisponible.')
      const reader = response.body.getReader()
      const decoder = new TextDecoder()
      let buffer = ''
      while (true) {
        const { value, done } = await reader.read()
        buffer += decoder.decode(value, { stream: !done })
        const frames = buffer.split('\n\n')
        buffer = frames.pop() ?? ''
        for (const frame of frames) {
          const event = parseSseFrame(frame)
          if (!event) continue
          const eventElapsed = Number(event.elapsed ?? (performance.now() - started) / 1000)
          setElapsed(eventElapsed)
          if (event.type === 'agent') {
            const node = event.node as AgentKey
            const status = event.status as AgentStatus
            if (AGENTS.some((agent) => agent.id === node)) {
              setStatuses((current) => ({ ...current, [node]: status }))
            }
          } else if (event.type === 'timeline') {
            addTimeline(String(event.message ?? ''), eventElapsed)
          } else if (event.type === 'complete') {
            setResult(event.result as AnalysisResult)
            setElapsed(eventElapsed)
            setActiveTab('report')
          } else if (event.type === 'error') {
            throw new Error(String(event.message ?? 'L’analyse a échoué.'))
          }
        }
        if (done) break
      }
    } catch (caught) {
      if (caught instanceof DOMException && caught.name === 'AbortError') return
      setError(caught instanceof Error ? caught.message : 'Erreur inconnue pendant l’analyse.')
      setStatuses((current) => {
        const active = Object.entries(current).find(([, status]) => status === 'running')?.[0] as AgentKey | undefined
        return active ? { ...current, [active]: 'waiting' } : current
      })
    } finally {
      setRunning(false)
    }
  }, [addTimeline, running])

  const start = () => {
    const request: AnalyzeRequest = {
      ...(uploadedPositions ? { positions: uploadedPositions } : { portfolio_file: selectedName }),
      query: query.trim() || 'Analyze diversification and risk',
      mock_mode: mockMode,
    }
    if (!request.positions && !request.portfolio_file) {
      setError('Choisissez un portefeuille avant de démarrer.')
      return
    }
    void runAnalysis(request)
  }

  const handleUpload = async (file?: File) => {
    if (!file) return
    try {
      const parsed: unknown = JSON.parse(await file.text())
      if (!Array.isArray(parsed)) throw new Error('Le fichier doit contenir une liste JSON de positions.')
      setUploadedPositions(parsed as Position[])
      setUploadName(file.name)
      setUploadError('')
      setResult(null)
    } catch (caught) {
      setUploadedPositions(null)
      setUploadError(caught instanceof Error ? caught.message : 'Fichier JSON invalide.')
    }
  }

  const setMode = (mode: QueryMode) => {
    setQueryMode(mode)
    if (mode === 'report') setQuery('Analyze diversification and risk')
    if (mode === 'market') setQuery('What recent market news could affect these holdings?')
    if (mode === 'custom') setQuery('')
  }

  const downloadReport = () => {
    if (!result?.report) return
    const url = URL.createObjectURL(new Blob([result.report], { type: 'text/markdown' }))
    const link = document.createElement('a')
    link.href = url
    link.download = 'northstar-portfolio-report.md'
    link.click()
    URL.revokeObjectURL(url)
  }

  const titleCost = positions.length ? [...positions].sort((a, b) => b.total_invested - a.total_invested)[0] : null
  const titleWeight = titleCost && summary.total_invested
    ? titleCost.total_invested / summary.total_invested * 100
    : null
  const currency = positions[0]?.currency || 'USD'

  return (
    <div className={`app-shell${darkMode ? ' dark' : ''}`}>
      <header className="topbar">
        <div className="brand">
          <div className="brand-mark"><Activity size={17} strokeWidth={2.5} /></div>
          <span>Portfolio <b>Agents</b></span>
          <span className="top-divider" />
          <span className="product-context">PORTFOLIO INTELLIGENCE</span>
        </div>
        <div className="top-actions">
          <span className={`connection ${apiOnline ? 'online' : 'offline'}`}>
            <i /> {apiOnline ? 'API connectée' : 'Connexion API…'}
          </span>
          <button className={`mock-pill${mockMode ? ' selected' : ''}`} onClick={() => setMockMode((value) => !value)}>
            <Zap size={13} /> Mode {mockMode ? 'mock' : 'live'}
          </button>
          <button className="icon-button" aria-label="Changer le thème" onClick={() => setDarkMode((value) => !value)}>
            {darkMode ? <Sun size={17} /> : <Moon size={17} />}
          </button>
        </div>
      </header>

      <div className="workspace">
        <aside className="sidebar">
          <div className="side-heading">CONFIGURATION <span>01</span></div>
          <section className="side-section">
            <label className="field-label">Type de demande</label>
            <div className="mode-selector">
              <button className={queryMode === 'report' ? 'active' : ''} onClick={() => setMode('report')}>Rapport<br />complet</button>
              <button className={queryMode === 'market' ? 'active' : ''} onClick={() => setMode('market')}>Question de<br />marché</button>
              <button className={queryMode === 'custom' ? 'active' : ''} onClick={() => setMode('custom')}>Question<br />libre</button>
            </div>
          </section>

          <section className="side-section portfolio-section">
            <label className="field-label">Portefeuille</label>
            <div className="portfolio-options">
              {portfolios.map((portfolio, index) => (
                <label key={portfolio.name} className={`portfolio-option${!uploadedPositions && selectedName === portfolio.name ? ' active' : ''}`}>
                  <input
                    type="radio"
                    name="portfolio"
                    checked={!uploadedPositions && selectedName === portfolio.name}
                    onChange={() => { setSelectedName(portfolio.name); setUploadedPositions(null); setResult(null) }}
                  />
                  <span className={`portfolio-dot dot-${index % 4}`} />
                  <span>{portfolio.name}</span>
                  <small>{portfolio.summary.position_count}</small>
                </label>
              ))}
              <label className={`portfolio-option upload-option${uploadedPositions ? ' active' : ''}`}>
                <input type="radio" name="portfolio" checked={Boolean(uploadedPositions)} onChange={() => document.getElementById('portfolio-upload')?.click()} />
                <Upload size={15} />
                <span>{uploadedPositions ? uploadName : 'Importer un JSON'}</span>
              </label>
              <input id="portfolio-upload" className="visually-hidden" type="file" accept=".json,application/json" onChange={(event) => void handleUpload(event.target.files?.[0])} />
            </div>
            {uploadError && <p className="inline-error"><CircleAlert size={14} />{uploadError}</p>}
            <div className="mini-error">
              <span className="field-label">EXEMPLE D’ERREUR</span>
              <span><CircleAlert size={13} /> invalide.json</span>
            </div>
          </section>

          <section className="side-section">
            <label className="field-label" htmlFor="query">Précision <span>(facultative)</span></label>
            <textarea
              id="query"
              value={query}
              onChange={(event) => { setQuery(event.target.value); setQueryMode('custom') }}
              placeholder="Ex. Insiste sur le risque de taux…"
              rows={3}
            />
          </section>
          <div className="side-actions">
            {running
              ? <button className="cancel-button" onClick={() => abortRef.current?.abort()}><X size={15} /> Annuler l’analyse</button>
              : <button className="run-button" onClick={start} disabled={!apiOnline || (!selectedName && !uploadedPositions)}>
                <Play size={15} fill="currentColor" /> Lancer l’analyse
              </button>}
            <p><ShieldCheck size={13} /> Les cours simulés ne sont jamais présentés comme réels.</p>
          </div>

          <section className="portfolio-snapshot">
            <span className="snapshot-label">Total investi</span>
            <strong>{money(summary.total_invested, currency)}</strong>
            <div className="snapshot-stats">
              <div><span>Titres</span><b>{summary.position_count}</b></div>
              <div><span>Secteurs</span><b>{Object.keys(summary.sector_weights ?? {}).length || '—'}</b></div>
            </div>
            <div className="largest-position">
              <span>Plus grosse ligne, au coût</span>
              <b>{titleCost ? `${titleCost.symbol} ${titleWeight == null ? '' : `${titleWeight.toFixed(1)} %`}` : '—'}</b>
            </div>
            <details className="positions-details">
              <summary>Détail des positions <ChevronDown size={14} /></summary>
              <div className="position-mini-list">
                {positions.map((position) => <div key={`${position.symbol}-${position.sector}`}><b>{position.symbol}</b><span>{money(position.total_invested, position.currency || currency)}</span></div>)}
              </div>
            </details>
          </section>
          <div className="sidebar-footer"><HelpCircle size={14} /> Besoin d’aide ? <span>v1.0.0</span></div>
        </aside>

        <main className="main-content">
          <div className="page-heading">
            <div>
              <div className="breadcrumb">ESPACE D’ANALYSE <span>/</span> EXÉCUTION</div>
              <h1>Vue d’ensemble</h1>
              <p>Suivez le raisonnement des agents et explorez les sources utilisées.</p>
            </div>
            <button className="replay-button" onClick={() => requestRef.current && void runAnalysis(requestRef.current)} disabled={running || !requestRef.current}>
              <RotateCcw size={15} /> Rejouer
            </button>
          </div>
          {!apiOnline && <div className="api-warning"><CircleAlert size={16} /> L’API Python ne répond pas. Démarrez-la avec <code>uvicorn api:app --reload</code>.</div>}
          {error && <div className="error-banner"><CircleAlert size={17} /><span>{error}</span><button aria-label="Fermer" onClick={() => setError('')}><X size={15} /></button></div>}

          <nav className="content-tabs">
            <button className={activeTab === 'live' ? 'active' : ''} onClick={() => setActiveTab('live')}><Activity size={15} /> Exécution en direct</button>
            <button className={activeTab === 'report' ? 'active' : ''} onClick={() => setActiveTab('report')}><FileText size={15} /> Rapport {result?.report && <i />}</button>
            {result?.report && <span className="report-ready"><CheckCircle2 size={14} /> Analyse prête</span>}
          </nav>

          <section className="stat-grid" aria-label="Indicateurs de l’analyse">
            <Stat icon={<Layers3 size={15} />} label="Positions" value={String(summary.position_count)} foot="lues et validées" />
            <Stat icon={<BarChart3 size={15} />} label="Cours marché" value={String(quotes.filter((quote) => quote.price).length)} foot={mockMode ? 'données simulées' : 'cours vérifiables'} />
            <Stat icon={<Search size={15} />} label="Sources actualités" value={String(news.length)} foot="Tavily · 30 derniers jours" />
            <Stat icon={<Clock3 size={15} />} label="Durée" value={elapsed ? `${elapsed.toFixed(1)} s` : '00:00'} foot={running ? 'en cours' : 'temps total'} />
          </section>

          {activeTab === 'live' ? (
            <div className="execution-grid">
              <div className="left-stack">
                <section className="panel graph-panel">
                  <div className="panel-heading">
                    <div><h2>Agents</h2><p>Orchestration multi-agent LangGraph</p></div>
                    <span className={`running-badge${running ? ' busy' : ''}`}><i />{running ? 'EN COURS' : result ? 'TERMINÉ' : 'EN ATTENTE'}</span>
                  </div>
                  <div className="graph-canvas">
                    <svg className="flow-lines" viewBox="0 0 700 280" preserveAspectRatio="none" aria-hidden="true">
                      <defs><marker id="arrow" markerWidth="7" markerHeight="7" refX="5" refY="3.5" orient="auto"><path d="M0 0L7 3.5L0 7z" fill="#9ba9bd" /></marker></defs>
                      <path className={`flow-path ${statuses.read_portfolio_agent === 'completed' ? 'done' : ''}`} d="M350 66 L122 210" markerEnd="url(#arrow)" />
                      <path className={`flow-path ${statuses.search_agent !== 'waiting' ? 'active' : ''}`} d="M350 66 L350 210" markerEnd="url(#arrow)" />
                      <path className={`flow-path ${statuses.doc_writer_agent !== 'waiting' ? 'active' : ''}`} d="M350 66 L578 210" markerEnd="url(#arrow)" />
                    </svg>
                    <div className="supervisor-node">
                      <div className="supervisor-icon"><Activity size={16} /></div>
                      <div><b>Superviseur</b><span>team_supervisor</span></div>
                      <small>{running ? 'Décision en cours' : result ? 'Workflow terminé' : 'En attente de lancement'}</small>
                    </div>
                    <div className="agent-nodes">
                      {AGENTS.map((agent, index) => {
                        const Icon = agent.icon
                        const status = statuses[agent.id]
                        return (
                          <article className={`agent-node ${status}`} key={agent.id}>
                            <span className={`agent-number n-${index + 1}`}>{index + 1}</span>
                            <div className="agent-node-title"><Icon size={15} /><b>{agent.short}</b></div>
                            <code>{agent.id}</code>
                            <span className="agent-detail">{agent.detail}</span>
                            <span className={`agent-status ${status}`}>
                              {status === 'completed' ? <Check size={13} /> : status === 'running' ? <LoaderCircle size={13} className="spin" /> : <span className="status-dot" />}
                              {status === 'completed' ? 'Terminé' : status === 'running' ? 'En cours' : 'En attente'}
                            </span>
                          </article>
                        )
                      })}
                    </div>
                  </div>
                  <div className="graph-legend"><span><i className="legend-done" /> Terminé</span><span><i className="legend-running" /> Actif</span><span><i className="legend-waiting" /> En attente</span></div>
                </section>

                <section className="panel holdings-panel">
                  <div className="panel-heading">
                    <div><h2>Répartition du portefeuille</h2><p>Allocation calculée depuis les montants fournis</p></div>
                    <span className="subtle-count">{positions.length} lignes</span>
                  </div>
                  {sectorData.length ? (
                    <div className="allocation-chart">
                      {sectorData.map((sector, index) => (
                        <div className="allocation-row" key={sector.name}>
                          <span>{sector.name}</span>
                          <div className="allocation-track">
                            <i style={{ width: `${sector.weight}%`, background: COLORS[index % COLORS.length] }} />
                          </div>
                          <b>{sector.weight.toFixed(1)}%</b>
                        </div>
                      ))}
                    </div>
                  ) : <div className="empty-chart"><BarChart3 size={22} /> Les devises doivent correspondre pour comparer les secteurs.</div>}
                  <div className="holdings-list">
                    {positions.slice(0, 5).map((position, index) => {
                      const quote = quotes.find((item) => item.symbol === position.symbol)
                      return <div className="holding-row" key={`${position.symbol}-${position.sector}`}>
                        <span className="ticker-color" style={{ background: COLORS[index % COLORS.length] }}>{position.symbol.slice(0, 1)}</span>
                        <div className="holding-name"><b>{position.symbol}</b><span>{position.sector}</span></div>
                        <div className="holding-value"><b>{money(position.total_invested, position.currency || currency)}</b><span>{quote?.price ? `${money(quote.price, quote.currency)} / titre` : 'Cours en attente'}</span></div>
                        {quote?.source_url?.startsWith('https://')
                          ? <a className="source-link" href={quote.source_url} target="_blank" rel="noreferrer">Source <ArrowRight size={12} /></a>
                          : quote?.is_mock && <span className="mock-source">Mock</span>}
                      </div>
                    })}
                    {positions.length > 5 && <div className="more-holdings">+ {positions.length - 5} autres positions</div>}
                  </div>
                </section>
              </div>

              <section className="panel timeline-panel">
                <div className="panel-heading timeline-heading">
                  <div><h2>Chronologie</h2><p>Décisions, outils et recherches des agents</p></div>
                  <div className="timeline-filters">
                    <button className={!decisionsOnly ? 'active' : ''} onClick={() => setDecisionsOnly(false)}>Tout <span>{timeline.length}</span></button>
                    <button className={decisionsOnly ? 'active' : ''} onClick={() => setDecisionsOnly(true)}>Décisions</button>
                  </div>
                </div>
                <div className="timeline-list">
                  {filteredTimeline.length ? filteredTimeline.map((item) => {
                    const isSearch = /actualité|recherche/i.test(item.message)
                    const isCheck = /terminé|valid|superviseur/i.test(item.message)
                    const Icon = isSearch ? Search : isCheck ? CheckCircle2 : Wrench
                    return <article className="timeline-event" key={item.id}>
                      <time>+{item.elapsed.toFixed(2)}s</time>
                      <span className={`timeline-icon${isCheck ? ' success' : isSearch ? ' search' : ''}`}><Icon size={13} /></span>
                      <p>{item.message}</p>
                    </article>
                  }) : <div className="timeline-empty"><div className="empty-orbit"><Activity size={21} /></div><b>Prêt à démarrer</b><p>Les agents et leurs recherches apparaîtront ici en temps réel.</p><button onClick={start} disabled={!apiOnline}><Play size={13} /> Lancer l’analyse</button></div>}
                </div>
                <div className="timeline-footer"><span><span className="live-dot" /> {running ? 'Flux d’événements actif' : 'Événements de la session'}</span><span>{timeline.length} événements</span></div>
              </section>
            </div>
          ) : (
            <section className="panel report-panel">
              <div className="panel-heading">
                <div><h2>Rapport d’analyse</h2><p>Investment Portfolio Analysis · anglais</p></div>
                {result?.report && <button className="download-button" onClick={downloadReport}><ArrowDownToLine size={15} /> Télécharger .md</button>}
              </div>
              {result?.report
                ? <article className="markdown-report"><ReactMarkdown>{result.report}</ReactMarkdown></article>
                : <div className="report-placeholder"><FileText size={26} /><h3>Votre rapport sera généré ici</h3><p>Lancez l’analyse pour obtenir le rapport sourcé, les performances vérifiables et les recommandations.</p><button className="run-button" onClick={() => setActiveTab('live')}><ArrowRight size={15} /> Voir l’exécution</button></div>}
              {news.length > 0 && <div className="news-sources"><h3>Sources d’actualité</h3>{news.map((item) => <a href={item.url} key={item.url} target="_blank" rel="noreferrer"><span><b>{item.title}</b><small>{item.published_date ?? 'Publication récente'} · {item.url}</small></span><ArrowRight size={15} /></a>)}</div>}
            </section>
          )}
          <footer className="main-footer"><span>Northstar · Analyse assistée par workflow multi-agent</span><span><ShieldCheck size={13} /> Information uniquement — pas un conseil financier</span></footer>
        </main>
      </div>
    </div>
  )
}

function Stat({ icon, label, value, foot }: { icon: ReactNode; label: string; value: string; foot: string }) {
  return <article className="stat-card"><span className="stat-icon">{icon}</span><div className="stat-copy"><span>{label}</span><b>{value}</b><small>{foot}</small></div></article>
}

export default App

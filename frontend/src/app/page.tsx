"use client";

import React, { useState, useEffect, useRef } from 'react';
import { 
  Search, Settings, Download, Copy, Plus, FileText, CheckCircle2, 
  AlertTriangle, Globe, Building2, Users, Phone, Mail, Link2, 
  ExternalLink, Code, History, Sparkles, BookOpen, Cpu, DollarSign,
  Check, Loader2
} from 'lucide-react';
import { ReportRenderer } from '../components/ReportRenderer';
import { StatusTracker } from '../components/StatusTracker';

const API_BASE = process.env.NEXT_PUBLIC_API_URL || 'http://localhost:8000';

interface CompanyOverview {
  name: string;
  website: string;
  hq?: string;
  address?: string;
  phone?: string;
  email?: string;
  founders?: string;
  linkedin?: string;
  technologies?: string;
  funding?: string;
  recent_news: string[];
}

interface Competitor {
  name: string;
  website: string;
  reason: string;
  industry: string;
  products: string;
  country: string;
}

interface ResearchReport {
  company_info: CompanyOverview;
  markdown_report: string;
  competitors: Competitor[];
  timestamp: string;
}

interface HistoryItem {
  name: string;
  domain: string;
  website: string;
}

interface OpenRouterModel {
  id: string;
  name: string;
}

export default function Home() {
  // Input Form
  const [query, setQuery] = useState('');
  const [selectedModel, setSelectedModel] = useState('meta-llama/llama-3.1-70b-instruct');
  const [models, setModels] = useState<OpenRouterModel[]>([]);
  
  // App States
  const [isRunning, setIsRunning] = useState(false);
  const [pipelineStatus, setPipelineStatus] = useState('');
  const [streamingReport, setStreamingReport] = useState('');
  const [error, setError] = useState('');
  const [discordUploaded, setDiscordUploaded] = useState(false);
  
  // Loaded Report Data
  const [activeReport, setActiveReport] = useState<ResearchReport | null>(null);
  const [activeTab, setActiveTab] = useState<'report' | 'profile' | 'competitors'>('report');
  
  // Navigation & Session Cache
  const [history, setHistory] = useState<HistoryItem[]>([]);
  const [isCopied, setIsCopied] = useState(false);
  const [showSettings, setShowSettings] = useState(false);

  // Dynamic Settings (Discord, Applicant details)
  const [settingsForm, setSettingsForm] = useState({
    discord_bot_token: '',
    discord_channel_id: '',
    applicant_name: '',
    applicant_email: ''
  });
  const [isSavingSettings, setIsSavingSettings] = useState(false);
  const [settingsSuccess, setSettingsSuccess] = useState(false);

  // References for UI layout
  const scrollRef = useRef<HTMLDivElement>(null);

  // Load Models, History & Settings on mount
  useEffect(() => {
    fetchModels();
    fetchHistory();
    fetchSettings();
  }, []);

  // Scroll to bottom of stream during live writing
  useEffect(() => {
    if (isRunning && scrollRef.current) {
      scrollRef.current.scrollIntoView({ behavior: 'smooth' });
    }
  }, [streamingReport, isRunning]);

  const fetchModels = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/research/models`);
      if (res.ok) {
        const data = await res.json();
        setModels(data);
      }
    } catch (err) {
      console.error("Failed to load models list", err);
    }
  };

  const fetchHistory = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/research/history`);
      if (res.ok) {
        const data = await res.json();
        setHistory(data);
      }
    } catch (err) {
      console.error("Failed to fetch session history", err);
    }
  };

  const fetchSettings = async () => {
    try {
      const res = await fetch(`${API_BASE}/api/settings`);
      if (res.ok) {
        const data = await res.json();
        setSettingsForm({
          discord_bot_token: data.discord_bot_token || '',
          discord_channel_id: data.discord_channel_id || '',
          applicant_name: data.applicant_name || '',
          applicant_email: data.applicant_email || ''
        });
      }
    } catch (err) {
      console.error("Failed to fetch settings", err);
    }
  };

  const saveSettings = async (e: React.FormEvent) => {
    e.preventDefault();
    setIsSavingSettings(true);
    setSettingsSuccess(false);
    try {
      const res = await fetch(`${API_BASE}/api/settings`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify(settingsForm)
      });
      if (res.ok) {
        setSettingsSuccess(true);
        setTimeout(() => setSettingsSuccess(false), 3000);
      }
    } catch (err) {
      console.error("Failed to save settings", err);
    } finally {
      setIsSavingSettings(false);
    }
  };

  const handleResearchStart = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!query.trim()) return;

    // Reset old states
    setIsRunning(true);
    setPipelineStatus('🔄 Resolving company address and site details...');
    setStreamingReport('');
    setError('');
    setActiveReport(null);
    setDiscordUploaded(false);

    const isUrl = query.startsWith('http://') || query.startsWith('https://') || query.includes('.');

    try {
      const response = await fetch(`${API_BASE}/api/research/run`, {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({
          company_name: isUrl ? undefined : query,
          website_url: isUrl ? query : undefined,
          model: selectedModel
        })
      });

      if (!response.ok) {
        throw new Error(`HTTP error! status: ${response.status}`);
      }

      const reader = response.body?.getReader();
      const decoder = new TextDecoder();
      if (!reader) {
        throw new Error("Failed to initialize reader on SSE response body.");
      }

      let buffer = '';

      while (true) {
        const { done, value } = await reader.read();
        if (done) break;

        buffer += decoder.decode(value, { stream: true });
        
        let boundary = buffer.indexOf('\n\n');
        while (boundary !== -1) {
          const event = buffer.substring(0, boundary).trim();
          buffer = buffer.substring(boundary + 2);

          if (event.startsWith('data: ')) {
            const dataStr = event.substring(6).trim();
            try {
              const payload = JSON.parse(dataStr);
              if (payload.type === 'status') {
                setPipelineStatus(payload.message);
              } else if (payload.type === 'content') {
                setStreamingReport(prev => prev + payload.delta);
              } else if (payload.type === 'done') {
                setDiscordUploaded(payload.discord_uploaded);
                await loadReport(payload.domain);
                await fetchHistory();
                setIsRunning(false);
              } else if (payload.type === 'error') {
                setError(payload.message);
                setIsRunning(false);
              }
            } catch (err) {
              console.error("Error parsing event text:", event, err);
            }
          }
          boundary = buffer.indexOf('\n\n');
        }
      }
    } catch (err: any) {
      setError(err.message || 'Failed to establish connection to the backend pipeline.');
      setIsRunning(false);
    }
  };

  const loadReport = async (domain: string) => {
    try {
      const res = await fetch(`${API_BASE}/api/research/report/${domain}`);
      if (res.ok) {
        const data = await res.json();
        setActiveReport(data);
        setStreamingReport(data.markdown_report);
        setActiveTab('report');
      }
    } catch (err) {
      console.error("Failed to load details for report", err);
    }
  };

  const handleCopy = () => {
    if (!streamingReport) return;
    navigator.clipboard.writeText(streamingReport);
    setIsCopied(true);
    setTimeout(() => setIsCopied(false), 2000);
  };

  const getCleanDomain = (url: string) => {
    try {
      const parsed = new URL(url);
      return parsed.hostname.replace('www.', '');
    } catch {
      return url;
    }
  };

  return (
    <div className="flex h-screen w-screen overflow-hidden bg-[#090d16] bg-grid-pattern text-slate-100">
      
      {/* =======================================================
          SIDEBAR
          ======================================================= */}
      <aside className="hidden md:flex flex-col w-72 bg-slate-950/80 backdrop-blur-xl border-r border-slate-900">
        {/* Title branding */}
        <div className="p-6 border-b border-slate-900/60 flex items-center justify-between">
          <div className="flex items-center space-x-2.5">
            <div className="p-1.5 rounded-lg bg-blue-600">
              <Sparkles className="h-5 w-5 text-white" />
            </div>
            <span className="font-extrabold text-lg tracking-tight bg-gradient-to-r from-blue-400 to-indigo-300 bg-clip-text text-transparent">
              CompanyIntel
            </span>
          </div>
          <span className="px-2 py-0.5 text-[10px] font-semibold bg-blue-900/50 border border-blue-800 text-blue-300 rounded-md">
            v1.0
          </span>
        </div>

        {/* Action button */}
        <div className="p-4">
          <button 
            onClick={() => {
              setActiveReport(null);
              setStreamingReport('');
              setIsRunning(false);
              setError('');
              setQuery('');
            }}
            className="w-full py-2.5 px-4 rounded-xl bg-slate-900 border border-slate-800 hover:bg-slate-800 hover:border-slate-700 text-slate-200 font-semibold flex items-center justify-center space-x-2 transition-all shadow-lg"
          >
            <Plus className="h-4 w-4" />
            <span>New Research Run</span>
          </button>
        </div>

        {/* History Area */}
        <div className="flex-1 overflow-y-auto px-4 py-2 space-y-1">
          <div className="flex items-center space-x-2 px-2 pb-2 text-[11px] font-semibold text-slate-500 uppercase tracking-wider">
            <History className="h-3 w-3" />
            <span>Session History</span>
          </div>
          
          {history.length === 0 ? (
            <div className="text-center p-6 text-slate-600 text-xs">
              No reports generated in this session.
            </div>
          ) : (
            history.map((item) => {
              const isActive = activeReport?.company_info?.website === item.website;
              return (
                <button
                  key={item.domain}
                  onClick={() => loadReport(item.domain)}
                  className={`w-full text-left py-2 px-3 rounded-lg text-xs flex items-center justify-between transition-all ${
                    isActive 
                      ? "bg-blue-600/10 text-blue-400 border border-blue-500/20" 
                      : "text-slate-400 hover:bg-slate-900 hover:text-slate-200"
                  }`}
                >
                  <div className="truncate pr-2">
                    <p className="font-semibold truncate">{item.name}</p>
                    <p className="text-[10px] text-slate-500 truncate">{getCleanDomain(item.website)}</p>
                  </div>
                  <FileText className="h-3.5 w-3.5 shrink-0 text-slate-500" />
                </button>
              );
            })
          )}
        </div>

        {/* Sidebar Footer */}
        <div className="p-4 border-t border-slate-900 bg-slate-950/40">
          <button
            onClick={() => setShowSettings(true)}
            className="w-full flex items-center justify-between p-2 rounded-lg text-slate-400 hover:bg-slate-900 hover:text-slate-200 text-xs transition-all"
          >
            <div className="flex items-center space-x-2">
              <Settings className="h-4 w-4" />
              <span className="font-medium">Discord & Applicant Config</span>
            </div>
          </button>
        </div>
      </aside>

      {/* =======================================================
          MAIN CONTENT AREA
          ======================================================= */}
      <main className="flex-1 flex flex-col h-full overflow-hidden relative">
        <div className="absolute top-0 right-0 w-[50%] h-[30%] radial-glow pointer-events-none select-none"></div>

        {/* Mobile Header */}
        <header className="md:hidden flex items-center justify-between px-4 py-3 bg-slate-950 border-b border-slate-900">
          <div className="flex items-center space-x-2">
            <Sparkles className="h-5 w-5 text-blue-500" />
            <span className="font-extrabold text-sm tracking-tight text-white">CompanyIntel</span>
          </div>
          <div className="flex items-center space-x-2">
            <button 
              onClick={() => {
                setActiveReport(null);
                setStreamingReport('');
                setIsRunning(false);
                setError('');
                setQuery('');
              }}
              className="p-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-300"
            >
              <Plus className="h-4 w-4" />
            </button>
            <button 
              onClick={() => setShowSettings(true)}
              className="p-1.5 rounded-lg bg-slate-900 border border-slate-800 text-slate-300"
            >
              <Settings className="h-4 w-4" />
            </button>
          </div>
        </header>

        {/* Main Work Content */}
        <div className="flex-1 overflow-y-auto px-4 md:px-8 py-6 md:py-8 flex flex-col">
          
          {/* Welcome Screen / Entry Form */}
          {!activeReport && !isRunning && (
            <div className="my-auto max-w-2xl mx-auto w-full text-center space-y-8">
              <div className="space-y-4">
                <div className="inline-flex items-center space-x-2 px-3 py-1 rounded-full bg-blue-500/10 border border-blue-500/30 text-blue-400 text-xs font-semibold">
                  <Sparkles className="h-3 w-3" />
                  <span>Production Quality Business Intelligence</span>
                </div>
                <h1 className="text-4xl md:text-5xl font-extrabold tracking-tight text-white leading-tight">
                  Deep AI Company <br/>
                  <span className="bg-gradient-to-r from-blue-400 via-indigo-300 to-emerald-400 bg-clip-text text-transparent">
                    Research Assistant
                  </span>
                </h1>
                <p className="text-slate-400 text-sm md:text-base leading-relaxed">
                  Enter a target company name or corporate website URL. The engine crawls the active pages, scans public search records, compiles news indices, discovers competitors, and outputs a formatted business analysis report with a downloadable ReportLab PDF.
                </p>
              </div>

              {/* Form Input */}
              <form onSubmit={handleResearchStart} className="space-y-4 text-left">
                <div className="relative group">
                  <input
                    type="text"
                    value={query}
                    onChange={(e) => setQuery(e.target.value)}
                    placeholder="Enter company name or URL (e.g. Stripe or stripe.com)"
                    className="w-full pl-12 pr-4 py-3.5 bg-slate-950/70 border border-slate-800 focus:border-blue-500/80 rounded-2xl outline-none text-white text-sm md:text-base placeholder-slate-500 shadow-2xl transition-all focus:ring-4 focus:ring-blue-900/30"
                  />
                  <Search className="absolute left-4 top-4 h-5 w-5 text-slate-500 group-focus-within:text-blue-400 transition-colors" />
                </div>

                <div className="flex flex-col sm:flex-row gap-4 items-stretch sm:items-center justify-between">
                  {/* Model select */}
                  <div className="flex-1 flex items-center space-x-2">
                    <span className="text-xs text-slate-500 font-mono">Model:</span>
                    <select
                      value={selectedModel}
                      onChange={(e) => setSelectedModel(e.target.value)}
                      className="bg-slate-900 border border-slate-800 rounded-lg py-1.5 px-3 text-xs text-slate-300 outline-none focus:border-blue-500"
                    >
                      {models.map(m => (
                        <option key={m.id} value={m.id}>{m.name}</option>
                      ))}
                      {models.length === 0 && (
                        <option value="meta-llama/llama-3.1-70b-instruct">Llama 3.1 70B</option>
                      )}
                    </select>
                  </div>

                  <button
                    type="submit"
                    className="py-2.5 px-6 rounded-xl bg-blue-600 hover:bg-blue-500 text-white font-bold text-sm tracking-wide shadow-lg hover:shadow-blue-500/20 active:scale-95 transition-all flex items-center justify-center space-x-2"
                  >
                    <span>Begin Search Run</span>
                  </button>
                </div>
              </form>

              {/* Quick Suggestions */}
              <div className="pt-4 flex flex-wrap justify-center gap-2">
                {['https://stripe.com', 'Retool', 'https://vercel.com', 'Linear'].map(s => (
                  <button
                    key={s}
                    onClick={() => setQuery(s)}
                    className="px-3 py-1.5 rounded-lg bg-slate-950 border border-slate-900 text-slate-500 text-xs hover:border-slate-800 hover:text-slate-300 transition-all font-mono"
                  >
                    {s}
                  </button>
                ))}
              </div>
            </div>
          )}

          {/* Stepper / Live streaming page */}
          {isRunning && (
            <div className="max-w-4xl mx-auto w-full space-y-8 flex-1 flex flex-col justify-start">
              <StatusTracker 
                currentStatus={pipelineStatus} 
                error={error || undefined}
                discordUploaded={discordUploaded}
              />

              {streamingReport && (
                <div className="w-full bg-slate-950/60 backdrop-blur-xl border border-slate-900 rounded-2xl p-6 shadow-2xl space-y-4">
                  <div className="flex items-center space-x-2 border-b border-slate-900 pb-3 text-xs text-slate-500 font-mono">
                    <span className="flex h-2 w-2 rounded-full bg-blue-500 animate-ping"></span>
                    <span>Live Streaming AI Analysis report:</span>
                  </div>
                  <ReportRenderer content={streamingReport} />
                  <div ref={scrollRef} />
                </div>
              )}
            </div>
          )}

          {/* Error Message outside streaming */}
          {error && !isRunning && (
            <div className="max-w-xl mx-auto w-full p-4 rounded-xl bg-rose-500/10 border border-rose-500/30 text-rose-300 flex items-start space-x-3 mb-6">
              <AlertTriangle className="h-5 w-5 shrink-0 mt-0.5" />
              <div>
                <p className="font-bold text-sm">Execution Error Encountered</p>
                <p className="text-xs text-rose-400 mt-1 font-mono">{error}</p>
              </div>
            </div>
          )}

          {/* Completed Report Dashboard */}
          {activeReport && !isRunning && (
            <div className="max-w-5xl mx-auto w-full space-y-6 flex-1 flex flex-col">
              
              {/* Report Header Card */}
              <div className="bg-slate-950/70 backdrop-blur-xl border border-slate-900 rounded-2xl p-6 shadow-xl flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
                <div>
                  <div className="flex items-center space-x-3">
                    <h2 className="text-2xl font-black text-white">{activeReport.company_info.name}</h2>
                    <span className="px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-[10px] font-bold font-mono">
                      REPORT COMPLETE
                    </span>
                  </div>
                  <a 
                    href={activeReport.company_info.website} 
                    target="_blank" 
                    rel="noreferrer"
                    className="text-xs text-blue-400 flex items-center space-x-1.5 mt-1 hover:underline"
                  >
                    <Globe className="h-3 w-3" />
                    <span>{activeReport.company_info.website}</span>
                    <ExternalLink className="h-3 w-3" />
                  </a>
                </div>

                <div className="flex flex-wrap items-center gap-2">
                  <a
                    href={`${API_BASE}/api/research/download/${getCleanDomain(activeReport.company_info.website)}`}
                    download
                    className="py-2 px-4 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs flex items-center space-x-2 shadow-lg transition-all"
                  >
                    <Download className="h-3.5 w-3.5" />
                    <span>Download Premium PDF</span>
                  </a>

                  <button
                    onClick={handleCopy}
                    className="py-2 px-3 rounded-lg bg-slate-900 border border-slate-800 hover:bg-slate-800 text-slate-300 font-bold text-xs flex items-center space-x-2 transition-all"
                  >
                    {isCopied ? <Check className="h-3.5 w-3.5 text-emerald-500" /> : <Copy className="h-3.5 w-3.5" />}
                    <span>{isCopied ? 'Copied' : 'Copy markdown'}</span>
                  </button>

                  <button
                    onClick={() => {
                      setActiveReport(null);
                      setStreamingReport('');
                      setQuery('');
                    }}
                    className="py-2 px-3 rounded-lg bg-slate-950 border border-slate-900 hover:border-slate-800 text-slate-400 text-xs font-bold transition-all"
                  >
                    New Search
                  </button>
                </div>
              </div>

              {/* Navigation Tabs */}
              <div className="flex space-x-1 border-b border-slate-900">
                <button
                  onClick={() => setActiveTab('report')}
                  className={`py-2.5 px-4 font-bold text-xs md:text-sm border-b-2 outline-none transition-all ${
                    activeTab === 'report' 
                      ? 'border-blue-500 text-blue-400' 
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <div className="flex items-center space-x-1.5">
                    <BookOpen className="h-3.5 w-3.5" />
                    <span>Intelligence Analysis</span>
                  </div>
                </button>

                <button
                  onClick={() => setActiveTab('profile')}
                  className={`py-2.5 px-4 font-bold text-xs md:text-sm border-b-2 outline-none transition-all ${
                    activeTab === 'profile' 
                      ? 'border-blue-500 text-blue-400' 
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <div className="flex items-center space-x-1.5">
                    <Building2 className="h-3.5 w-3.5" />
                    <span>Company Profile</span>
                  </div>
                </button>

                <button
                  onClick={() => setActiveTab('competitors')}
                  className={`py-2.5 px-4 font-bold text-xs md:text-sm border-b-2 outline-none transition-all ${
                    activeTab === 'competitors' 
                      ? 'border-blue-500 text-blue-400' 
                      : 'border-transparent text-slate-400 hover:text-slate-200'
                  }`}
                >
                  <div className="flex items-center space-x-1.5">
                    <Cpu className="h-3.5 w-3.5" />
                    <span>Competitor Map ({activeReport.competitors.length})</span>
                  </div>
                </button>
              </div>

              {/* Tab Outputs */}
              <div className="flex-1 bg-slate-950/40 border border-slate-900/60 rounded-2xl p-6 shadow-lg min-h-[400px]">
                
                {/* AI Markdown Report */}
                {activeTab === 'report' && (
                  <div className="space-y-4">
                    <ReportRenderer content={activeReport.markdown_report} />
                  </div>
                )}

                {/* Company profile Details */}
                {activeTab === 'profile' && (
                  <div className="space-y-6">
                    <h3 className="text-lg font-bold text-white border-b border-slate-900 pb-2">Public Records Overview</h3>
                    <div className="grid grid-cols-1 md:grid-cols-2 gap-4">
                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <Building2 className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">Headquarters</p>
                          <p className="text-sm mt-0.5 text-slate-200">{activeReport.company_info.hq || 'Not Found'}</p>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <Globe className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">Official Address</p>
                          <p className="text-sm mt-0.5 text-slate-200">{activeReport.company_info.address || 'Not Found'}</p>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <Users className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">Founders</p>
                          <p className="text-sm mt-0.5 text-slate-200">{activeReport.company_info.founders || 'Not Found'}</p>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <DollarSign className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">Funding & Valuation</p>
                          <p className="text-sm mt-0.5 text-slate-200">{activeReport.company_info.funding || 'Not Found'}</p>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <Phone className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">Phone Number</p>
                          <p className="text-sm mt-0.5 text-slate-200">{activeReport.company_info.phone || 'Not Found'}</p>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <Mail className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">Email Address</p>
                          <p className="text-sm mt-0.5 text-slate-200">{activeReport.company_info.email || 'Not Found'}</p>
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <Link2 className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">LinkedIn Profile</p>
                          {activeReport.company_info.linkedin !== 'Not Found' ? (
                            <a href={activeReport.company_info.linkedin} target="_blank" rel="noreferrer" className="text-sm mt-0.5 text-blue-400 hover:underline flex items-center space-x-1">
                              <span>LinkedIn Page</span>
                              <ExternalLink className="h-3 w-3" />
                            </a>
                          ) : (
                            <p className="text-sm mt-0.5 text-slate-200">Not Found</p>
                          )}
                        </div>
                      </div>

                      <div className="p-4 rounded-xl bg-slate-950/60 border border-slate-900 flex items-start space-x-3">
                        <Code className="h-5 w-5 text-slate-500 shrink-0 mt-0.5" />
                        <div>
                          <p className="text-[10px] text-slate-500 font-bold uppercase tracking-wider font-mono">Identified Tech Stack</p>
                          <p className="text-xs mt-1 text-slate-300 font-mono leading-relaxed">{activeReport.company_info.technologies || 'Not Found'}</p>
                        </div>
                      </div>
                    </div>

                    <div className="pt-4">
                      <h4 className="text-sm font-bold text-white mb-2">Google News References</h4>
                      {activeReport.company_info.recent_news.length === 0 ? (
                        <p className="text-xs text-slate-500">No news indexing retrieved.</p>
                      ) : (
                        <div className="space-y-2">
                          {activeReport.company_info.recent_news.map((news, idx) => (
                            <div key={idx} className="p-3 bg-slate-950/40 border border-slate-900 rounded-xl text-xs leading-relaxed text-slate-400">
                              {news}
                            </div>
                          ))}
                        </div>
                      )}
                    </div>
                  </div>
                )}

                {/* Competitors Map */}
                {activeTab === 'competitors' && (
                  <div className="space-y-6">
                    <div className="border-b border-slate-900 pb-2 flex items-center justify-between">
                      <h3 className="text-lg font-bold text-white">Competitor Landscapes</h3>
                      <span className="px-2 py-0.5 rounded-full bg-blue-900/30 text-blue-400 border border-blue-800 text-[10px] font-bold">
                        AI Evaluated
                      </span>
                    </div>

                    {activeReport.competitors.length === 0 ? (
                      <div className="text-center p-12 text-slate-500 text-sm">No competitors mapped.</div>
                    ) : (
                      <div className="space-y-4">
                        {activeReport.competitors.map((comp, idx) => (
                          <div key={idx} className="p-5 rounded-2xl bg-slate-950/80 border border-slate-900 hover:border-slate-800 transition-all flex flex-col md:flex-row justify-between gap-4">
                            <div className="space-y-1.5 flex-1 pr-4">
                              <div className="flex items-center space-x-2">
                                <h4 className="text-base font-bold text-slate-100">{comp.name}</h4>
                                <span className="px-1.5 py-0.5 bg-slate-900 text-slate-400 border border-slate-800 text-[9px] rounded font-semibold">
                                  {comp.country}
                                </span>
                              </div>
                              <p className="text-xs text-blue-400 font-mono flex items-center space-x-1">
                                <Globe className="h-3 w-3" />
                                <a href={comp.website} target="_blank" rel="noreferrer" className="hover:underline">{comp.website}</a>
                              </p>
                              <p className="text-xs text-slate-400 mt-2"><strong className="text-slate-300 font-medium">Competitor Reason:</strong> {comp.reason}</p>
                            </div>

                            <div className="md:w-56 space-y-2 shrink-0 border-t md:border-t-0 md:border-l border-slate-900 pt-3 md:pt-0 md:pl-4 flex flex-col justify-center">
                              <div>
                                <p className="text-[9px] text-slate-500 font-bold uppercase tracking-wider font-mono">Industry Segment</p>
                                <p className="text-xs text-slate-300 font-semibold">{comp.industry}</p>
                              </div>
                              <div>
                                <p className="text-[9px] text-slate-500 font-bold uppercase tracking-wider font-mono">Primary Offerings</p>
                                <p className="text-xs text-slate-300">{comp.products}</p>
                              </div>
                            </div>
                          </div>
                        ))}
                      </div>
                    )}
                  </div>
                )}
              </div>

              {/* Document footer meta */}
              <div className="text-center text-[10px] text-slate-600 py-4 border-t border-slate-900">
                Prepared by {settingsForm.applicant_name || 'System Analyst'} ({settingsForm.applicant_email || 'research@system.local'}) &bull; Created at {activeReport.timestamp}
              </div>
            </div>
          )}
        </div>
      </main>

      {/* =======================================================
          SETTINGS DRAWER MODAL
          ======================================================= */}
      {showSettings && (
        <div className="fixed inset-0 z-50 flex items-center justify-end bg-slate-950/60 backdrop-blur-sm">
          <div className="w-full max-w-md h-full bg-slate-950 border-l border-slate-900 shadow-2xl p-6 flex flex-col justify-between animate-in slide-in-from-right duration-200">
            <div className="space-y-6">
              <div className="flex items-center justify-between border-b border-slate-900 pb-4">
                <div className="flex items-center space-x-2">
                  <Settings className="h-5 w-5 text-blue-400" />
                  <h3 className="font-extrabold text-base text-white">Dynamic Integration Settings</h3>
                </div>
                <button
                  onClick={() => setShowSettings(false)}
                  className="text-slate-500 hover:text-slate-300 text-xs font-semibold"
                >
                  Close
                </button>
              </div>

              <form onSubmit={saveSettings} className="space-y-4">
                <div>
                  <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-1.5">
                    Discord Bot Token
                  </label>
                  <input
                    type="password"
                    value={settingsForm.discord_bot_token}
                    onChange={(e) => setSettingsForm({...settingsForm, discord_bot_token: e.target.value})}
                    placeholder="xoxb-xxxx-xxxx-..."
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-800 focus:border-blue-500 outline-none rounded-lg text-xs md:text-sm text-slate-300 placeholder-slate-600"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-1.5">
                    Discord Channel ID
                  </label>
                  <input
                    type="text"
                    value={settingsForm.discord_channel_id}
                    onChange={(e) => setSettingsForm({...settingsForm, discord_channel_id: e.target.value})}
                    placeholder="10928374659283..."
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-800 focus:border-blue-500 outline-none rounded-lg text-xs md:text-sm text-slate-300 placeholder-slate-600"
                  />
                </div>

                <div className="border-t border-slate-900 my-4 pt-4"></div>

                <div>
                  <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-1.5">
                    Applicant / Analyst Name
                  </label>
                  <input
                    type="text"
                    value={settingsForm.applicant_name}
                    onChange={(e) => setSettingsForm({...settingsForm, applicant_name: e.target.value})}
                    placeholder="Your Name"
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-800 focus:border-blue-500 outline-none rounded-lg text-xs md:text-sm text-slate-300"
                  />
                </div>

                <div>
                  <label className="block text-xs font-bold text-slate-400 uppercase tracking-wider mb-1.5">
                    Applicant / Analyst Email
                  </label>
                  <input
                    type="email"
                    value={settingsForm.applicant_email}
                    onChange={(e) => setSettingsForm({...settingsForm, applicant_email: e.target.value})}
                    placeholder="name@example.com"
                    className="w-full px-3 py-2 bg-slate-900 border border-slate-800 focus:border-blue-500 outline-none rounded-lg text-xs md:text-sm text-slate-300"
                  />
                </div>

                {settingsSuccess && (
                  <div className="p-3 bg-emerald-500/10 border border-emerald-500/30 text-emerald-400 text-xs rounded-lg flex items-center space-x-2">
                    <CheckCircle2 className="h-4 w-4" />
                    <span>Settings saved successfully.</span>
                  </div>
                )}

                <button
                  type="submit"
                  disabled={isSavingSettings}
                  className="w-full py-2.5 rounded-lg bg-blue-600 hover:bg-blue-500 text-white font-bold text-xs flex items-center justify-center space-x-2 transition-all disabled:opacity-55"
                >
                  {isSavingSettings ? <Loader2 className="h-4 w-4 animate-spin" /> : null}
                  <span>Save Configuration</span>
                </button>
              </form>
            </div>

            <div className="text-center text-[10px] text-slate-600 mt-6 pt-4 border-t border-slate-900">
              Settings entered here override environment variable configurations for the current browser session.
            </div>
          </div>
        </div>
      )}

    </div>
  );
}

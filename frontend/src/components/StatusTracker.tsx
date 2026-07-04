import React from 'react';

interface StatusTrackerProps {
  currentStatus: string;
  error?: string;
  discordUploaded?: boolean;
}

export const StatusTracker: React.FC<StatusTrackerProps> = ({ currentStatus, error, discordUploaded }) => {
  const steps = [
    { id: 0, label: "Validate Company Website", keywords: ["validation", "website", "finding"] },
    { id: 1, label: "Crawling Company Pages", keywords: ["crawl", "page", "robots"] },
    { id: 2, label: "Search Index & Competitors", keywords: ["collecting", "records", "competitor", "news"] },
    { id: 3, label: "AI Analysis Synthesis", keywords: ["openrouter", "intelligence", "report", "formatting"] },
    { id: 4, label: "Assemble Corporate PDF", keywords: ["pdf", "document", "building"] },
    { id: 5, label: "Discord Report Export", keywords: ["discord", "channel", "dispatching"] }
  ];

  // Determine current active step index based on keywords in status
  const getActiveStep = () => {
    if (error) return -1;
    const statusLower = currentStatus.toLowerCase();
    for (let i = steps.length - 1; i >= 0; i--) {
      const match = steps[i].keywords.some(kw => statusLower.includes(kw));
      if (match) return i;
    }
    return 0; // Default first step
  };

  const activeIndex = getActiveStep();

  return (
    <div className="w-full max-w-xl mx-auto bg-slate-900/60 backdrop-blur-xl border border-slate-800/80 rounded-2xl p-6 md:p-8 shadow-2xl">
      <div className="mb-6 text-center">
        <h3 className="text-lg font-bold text-white mb-1">Research Pipeline Processing</h3>
        <p className="text-xs md:text-sm text-slate-400 font-mono animate-pulse">{currentStatus}</p>
      </div>

      <div className="relative pl-6 space-y-6 border-l border-slate-800">
        {steps.map((step, idx) => {
          const isCompleted = idx < activeIndex;
          const isActive = idx === activeIndex && !error;
          const isPending = idx > activeIndex;
          const isFailed = error && idx === activeIndex;

          return (
            <div key={step.id} className="relative flex items-center">
              {/* Stepper Dot */}
              <span className={`absolute -left-[31px] flex h-4 w-4 items-center justify-center rounded-full border ${
                isCompleted 
                  ? "bg-emerald-500 border-emerald-500 shadow-md shadow-emerald-900/50" 
                  : isActive 
                  ? "bg-blue-600 border-blue-500 animate-pulse ring-4 ring-blue-900/30" 
                  : isFailed
                  ? "bg-rose-500 border-rose-500 shadow-md shadow-rose-900/50"
                  : "bg-slate-950 border-slate-800"
              }`}>
                {isCompleted && (
                  <svg className="h-2.5 w-2.5 text-white" fill="none" viewBox="0 0 24 24" stroke="currentColor" strokeWidth={3}>
                    <path strokeLinecap="round" strokeLinejoin="round" d="M5 13l4 4L19 7" />
                  </svg>
                )}
                {isFailed && (
                  <span className="text-[10px] font-black text-white">!</span>
                )}
              </span>

              {/* Step Title */}
              <div className="ml-4">
                <span className={`text-sm font-semibold transition-colors ${
                  isCompleted 
                    ? "text-slate-200" 
                    : isActive 
                    ? "text-blue-400 font-bold" 
                    : isFailed 
                    ? "text-rose-400 font-bold" 
                    : "text-slate-500"
                }`}>
                  {step.label}
                </span>
                
                {/* Micro Subtitle Messages */}
                {isActive && (
                  <span className="block text-[11px] text-slate-400 font-mono mt-0.5 animate-pulse">
                    Executing...
                  </span>
                )}
                {isCompleted && idx === 5 && (
                  <span className="block text-[11px] text-emerald-400 font-mono mt-0.5">
                    {discordUploaded ? "Uploaded to Discord Successfully" : "Skipped Discord Upload"}
                  </span>
                )}
                {isFailed && (
                  <span className="block text-[11px] text-rose-400 font-mono mt-0.5">
                    {error}
                  </span>
                )}
              </div>
            </div>
          );
        })}
      </div>
    </div>
  );
};

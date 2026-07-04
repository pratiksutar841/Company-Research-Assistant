import React from 'react';

interface ReportRendererProps {
  content: string;
}

export const ReportRenderer: React.FC<ReportRendererProps> = ({ content }) => {
  if (!content) return null;

  // Split content by double-newlines to differentiate block-level items
  const blocks = content.split('\n\n');

  const renderTextWithStyles = (text: string) => {
    // Bold: **text**
    const boldRegex = /\*\*(.*?)\*\*/g;
    const parts: React.ReactNode[] = [];
    let lastIndex = 0;
    let match;

    while ((match = boldRegex.exec(text)) !== null) {
      if (match.index > lastIndex) {
        parts.push(text.substring(lastIndex, match.index));
      }
      parts.push(
        <strong key={match.index} className="font-semibold text-slate-100">
          {match[1]}
        </strong>
      );
      lastIndex = boldRegex.lastIndex;
    }

    if (lastIndex < text.length) {
      parts.push(text.substring(lastIndex));
    }

    // Inline Code: `code`
    const finalParts: React.ReactNode[] = [];
    const codeRegex = /`(.*?)`/g;

    const processCode = (part: React.ReactNode, index: number): React.ReactNode => {
      if (typeof part !== 'string') return part;
      
      const subParts: React.ReactNode[] = [];
      let subLastIndex = 0;
      let subMatch;
      
      while ((subMatch = codeRegex.exec(part)) !== null) {
        if (subMatch.index > subLastIndex) {
          subParts.push(part.substring(subLastIndex, subMatch.index));
        }
        subParts.push(
          <code key={`${index}-${subMatch.index}`} className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-amber-500 font-mono text-xs">
            {subMatch[1]}
          </code>
        );
        subLastIndex = codeRegex.lastIndex;
      }
      
      if (subLastIndex < part.length) {
        subParts.push(part.substring(subLastIndex));
      }
      
      return subParts.length > 0 ? <React.Fragment key={index}>{subParts}</React.Fragment> : part;
    };

    if (parts.length > 0) {
      parts.forEach((part, i) => {
        finalParts.push(processCode(part, i));
      });
      return finalParts;
    }

    // Process raw text string for code blocks if no bold markdown found
    const rawCodeParts: React.ReactNode[] = [];
    let rawLastIndex = 0;
    let rawMatch;
    
    while ((rawMatch = codeRegex.exec(text)) !== null) {
      if (rawMatch.index > rawLastIndex) {
        rawCodeParts.push(text.substring(rawLastIndex, rawMatch.index));
      }
      rawCodeParts.push(
        <code key={rawMatch.index} className="px-1.5 py-0.5 rounded bg-slate-900 border border-slate-800 text-amber-500 font-mono text-xs">
          {rawMatch[1]}
        </code>
      );
      rawLastIndex = codeRegex.lastIndex;
    }
    
    if (rawLastIndex < text.length) {
      rawCodeParts.push(text.substring(rawLastIndex));
    }

    return rawCodeParts.length > 0 ? rawCodeParts : text;
  };

  return (
    <div className="space-y-4 text-slate-300 leading-relaxed text-sm md:text-base">
      {blocks.map((block, index) => {
        const trimmed = block.trim();
        if (!trimmed) return null;

        // Heading level 3
        if (trimmed.startsWith('### ')) {
          return (
            <h4 key={index} className="text-base md:text-lg font-semibold text-slate-100 mt-5 mb-2 flex items-center">
              {renderTextWithStyles(trimmed.replace('### ', ''))}
            </h4>
          );
        }

        // Heading level 2
        if (trimmed.startsWith('## ')) {
          return (
            <h3 key={index} className="text-lg md:text-xl font-bold text-blue-400 mt-8 mb-3 border-b border-slate-800 pb-2 tracking-tight">
              {renderTextWithStyles(trimmed.replace('## ', ''))}
            </h3>
          );
        }

        // Heading level 1
        if (trimmed.startsWith('# ')) {
          return (
            <h2 key={index} className="text-2xl md:text-3xl font-black text-white mt-8 mb-4 tracking-tight border-l-4 border-blue-500 pl-3">
              {renderTextWithStyles(trimmed.replace('# ', ''))}
            </h2>
          );
        }

        // Bullet lists
        if (trimmed.startsWith('- ') || trimmed.startsWith('* ')) {
          const items = trimmed.split('\n');
          return (
            <ul key={index} className="list-none space-y-2.5 my-3 pl-1">
              {items.map((item, itemIdx) => {
                const cleanItem = item.replace(/^[-*]\s+/, '');
                return (
                  <li key={itemIdx} className="flex items-start">
                    <span className="text-blue-500 mr-2.5 mt-1 select-none text-xs">&bull;</span>
                    <span className="flex-1">{renderTextWithStyles(cleanItem)}</span>
                  </li>
                );
              })}
            </ul>
          );
        }

        // Numbered list
        if (/^\d+\.\s+/.test(trimmed)) {
          const items = trimmed.split('\n');
          return (
            <ol key={index} className="list-decimal space-y-2 my-3 pl-5">
              {items.map((item, itemIdx) => {
                const cleanItem = item.replace(/^\d+\.\s+/, '');
                return (
                  <li key={itemIdx} className="pl-1">
                    {renderTextWithStyles(cleanItem)}
                  </li>
                );
              })}
            </ol>
          );
        }

        // Standard Paragraph
        return (
          <p key={index} className="text-slate-300">
            {renderTextWithStyles(trimmed)}
          </p>
        );
      })}
    </div>
  );
};

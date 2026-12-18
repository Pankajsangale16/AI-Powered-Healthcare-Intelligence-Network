import React, { useState } from 'react';
import ReactMarkdown, { Components } from 'react-markdown';
import remarkGfm from 'remark-gfm';
import { Bot, User, Copy, Check, ExternalLink, AlertTriangle } from 'lucide-react';
import { cn } from '@/lib/utils';

interface ChatBubbleProps {
  role: 'user' | 'assistant' | 'system';
  content: string;
  sources?: string[];
  isStreaming?: boolean;
}

function getHeadingText(children: React.ReactNode): string {
  return React.Children.toArray(children)
    .map((child) => (typeof child === 'string' || typeof child === 'number' ? String(child) : ''))
    .join('')
    .toLowerCase();
}

export const ChatBubble: React.FC<ChatBubbleProps> = ({
  role,
  content,
  sources = [],
  isStreaming = false,
}) => {
  const [copied, setCopied] = useState(false);

  const isUser = role === 'user';

  const handleCopy = () => {
    navigator.clipboard.writeText(content);
    setCopied(true);
    setTimeout(() => setCopied(false), 2000);
  };

  const markdownComponents: Components = {
    h1: ({ children }) => (
      <h2 className="text-base sm:text-lg font-bold text-foreground mt-4 first:mt-0 mb-2 pb-1 border-b border-border/60">
        {children}
      </h2>
    ),
    h2: ({ children }) => (
      <h3 className="text-base font-bold text-foreground mt-4 first:mt-0 mb-2 pb-1 border-b border-border/60">
        {children}
      </h3>
    ),
    h3: ({ children }) => {
      const text = getHeadingText(children);
      const isUrgent =
        text.includes('urgent') || text.includes('emergency') || text.includes('red flag');
      return (
        <h4
          className={cn(
            'flex items-center gap-1.5 text-sm sm:text-[15px] font-bold mt-4 first:mt-0 mb-1.5 pb-1 border-b border-border/50',
            isUrgent ? 'text-destructive border-destructive/30' : 'text-primary'
          )}
        >
          {isUrgent && <AlertTriangle className="h-4 w-4 shrink-0" />}
          <span>{children}</span>
        </h4>
      );
    },
    h4: ({ children }) => (
      <h5 className="text-sm font-semibold text-foreground mt-3 first:mt-0 mb-1">
        {children}
      </h5>
    ),
    p: ({ children }) => (
      <p
        className={cn(
          'text-sm leading-relaxed my-1.5 first:mt-0 last:mb-0',
          isUser ? 'text-primary-foreground' : 'text-card-foreground/95'
        )}
      >
        {children}
      </p>
    ),
    ul: ({ children }) => (
      <ul className="my-2 space-y-1.5 pl-5 list-disc marker:text-primary text-sm">
        {children}
      </ul>
    ),
    ol: ({ children }) => (
      <ol className="my-2 space-y-1.5 pl-5 list-decimal marker:text-primary marker:font-semibold text-sm">
        {children}
      </ol>
    ),
    li: ({ children }) => (
      <li className="leading-relaxed pl-0.5 text-card-foreground/95">{children}</li>
    ),
    strong: ({ children }) => (
      <strong
        className={cn(
          'font-semibold',
          isUser ? 'text-primary-foreground' : 'text-foreground'
        )}
      >
        {children}
      </strong>
    ),
    em: ({ children }) => (
      <em
        className={cn(
          'italic',
          isUser ? 'text-primary-foreground/90' : 'text-muted-foreground'
        )}
      >
        {children}
      </em>
    ),
    blockquote: ({ children }) => (
      <blockquote className="my-2.5 rounded-r-xl border-l-4 border-primary/70 bg-primary/5 px-3.5 py-2 text-xs sm:text-sm text-muted-foreground">
        {children}
      </blockquote>
    ),
    hr: () => <hr className="my-3 border-border/60" />,
    table: ({ children }) => (
      <div className="my-3 w-full overflow-x-auto rounded-xl border border-border bg-background/40">
        <table className="w-full border-collapse text-left text-xs sm:text-sm">
          {children}
        </table>
      </div>
    ),
    thead: ({ children }) => (
      <thead className="bg-muted/70 text-foreground border-b border-border">
        {children}
      </thead>
    ),
    tbody: ({ children }) => (
      <tbody className="divide-y divide-border/70">{children}</tbody>
    ),
    tr: ({ children }) => (
      <tr className="hover:bg-muted/30 transition-colors">{children}</tr>
    ),
    th: ({ children }) => (
      <th className="px-3 py-2 font-semibold text-foreground whitespace-nowrap">
        {children}
      </th>
    ),
    td: ({ children }) => (
      <td className="px-3 py-2 align-top leading-relaxed text-card-foreground/90">
        {children}
      </td>
    ),
    code: ({ className, children }) => {
      const isBlock = Boolean(className);
      if (isBlock) {
        return (
          <code className="block overflow-x-auto rounded-lg bg-muted p-3 font-mono text-xs text-foreground">
            {children}
          </code>
        );
      }
      return (
        <code className="rounded bg-muted px-1.5 py-0.5 font-mono text-xs text-foreground">
          {children}
        </code>
      );
    },
    pre: ({ children }) => <pre className="my-2 overflow-x-auto">{children}</pre>,
    a: ({ href, children }) => (
      <a
        href={href}
        target="_blank"
        rel="noopener noreferrer"
        className="text-primary underline underline-offset-2 hover:opacity-80"
      >
        {children}
      </a>
    ),
  };

  return (
    <div className={cn('flex w-full gap-3 py-2', isUser ? 'justify-end' : 'justify-start')}>
      {!isUser && (
        <div className="flex h-9 w-9 shrink-0 select-none items-center justify-center rounded-full bg-primary/10 border border-primary/20 text-primary">
          <Bot className="h-5 w-5" />
        </div>
      )}

      <div
        className={cn(
          'flex flex-col space-y-1.5 min-w-0 max-w-[92%] sm:max-w-[85%]',
          isUser ? 'items-end' : 'items-start'
        )}
      >
        <div
          className={cn(
            'relative w-full rounded-2xl px-4 py-3 text-sm shadow-sm transition-all',
            isUser
              ? 'bg-primary text-primary-foreground rounded-br-sm'
              : 'bg-card border border-border text-card-foreground rounded-bl-sm'
          )}
        >
          <div className="max-w-none break-words">
            {isUser ? (
              <p className="text-sm leading-relaxed whitespace-pre-wrap">{content}</p>
            ) : (
              <ReactMarkdown remarkPlugins={[remarkGfm]} components={markdownComponents}>
                {content}
              </ReactMarkdown>
            )}
            {isStreaming && (
              <span className="inline-block h-3.5 w-1.5 animate-pulse bg-primary ml-1 align-middle" />
            )}
          </div>

          {!isUser && content && !isStreaming && (
            <div className="flex justify-end pt-1.5 mt-2 border-t border-border/40">
              <button
                type="button"
                onClick={handleCopy}
                className="inline-flex items-center gap-1 text-[11px] text-muted-foreground hover:text-foreground touch-target h-7 px-2 rounded hover:bg-muted/60 transition-colors"
                aria-label="Copy response"
              >
                {copied ? <Check className="h-3 w-3 text-success" /> : <Copy className="h-3 w-3" />}
                <span>{copied ? 'Copied' : 'Copy'}</span>
              </button>
            </div>
          )}
        </div>

        {/* Citations / Sources */}
        {!isUser && sources && sources.length > 0 && (
          <div className="flex flex-wrap items-center gap-1.5 pt-1 pl-1 text-xs text-muted-foreground">
            <span className="font-medium">Sources:</span>
            {sources.map((src, i) => (
              <span
                key={i}
                className="inline-flex items-center gap-1 rounded bg-muted/80 px-2 py-0.5 text-[11px] border border-border/50"
              >
                <ExternalLink className="h-2.5 w-2.5 opacity-60" />
                {src}
              </span>
            ))}
          </div>
        )}
      </div>

      {isUser && (
        <div className="flex h-9 w-9 shrink-0 select-none items-center justify-center rounded-full bg-secondary text-secondary-foreground border border-border">
          <User className="h-5 w-5" />
        </div>
      )}
    </div>
  );
};

import { useState } from 'react';
import { Bot, ChevronDown, ChevronUp, Play, Wrench } from 'lucide-react';
import { Button, Card, CardBody } from '@/components/common';
import type { AgentDefinition } from '@/types/esg';
import { AgentStatusBadge } from './AgentStatusBadge';

interface AgentCardProps {
  agent: AgentDefinition;
  onRunAgent: (agentId: string) => void;
}

export function AgentCard({ agent, onRunAgent }: AgentCardProps) {
  const [expanded, setExpanded] = useState(false);

  return (
    <Card className="flex flex-col justify-between p-4">
      <div>
        <div className="flex items-start justify-between gap-2">
          <div className="flex items-center gap-2.5">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-sidebar text-white">
              <Bot className="h-4 w-4 text-teal-400" />
            </div>
            <div>
              <h3 className="text-sm font-semibold text-text-main">{agent.name}</h3>
              <p className="text-[11px] text-text-secondary">
                Last run: {agent.last_execution_at ?? 'Not executed yet'}
              </p>
            </div>
          </div>
          <AgentStatusBadge status={agent.registration_status} />
        </div>

        <p className="mt-3 text-xs text-text-secondary leading-relaxed">{agent.responsibility}</p>

        <div className="mt-3 grid grid-cols-3 gap-2 rounded-lg bg-workspace/70 p-2 text-center text-xs">
          <div>
            <p className="text-[10px] text-text-secondary">Success</p>
            <p className="font-semibold text-success">{agent.successful_executions}</p>
          </div>
          <div>
            <p className="text-[10px] text-text-secondary">Failed</p>
            <p className="font-semibold text-danger">{agent.failed_executions}</p>
          </div>
          <div>
            <p className="text-[10px] text-text-secondary">Avg Dur.</p>
            <p className="font-semibold text-text-main">
              {agent.avg_duration_ms !== null ? `${agent.avg_duration_ms} ms` : '—'}
            </p>
          </div>
        </div>

        <div className="mt-3 flex flex-wrap gap-1.5">
          {agent.tools.map((tool) => (
            <span
              key={tool}
              className="inline-flex items-center gap-1 rounded bg-slate-100 px-2 py-0.5 text-[11px] text-text-main"
            >
              <Wrench className="h-2.5 w-2.5 text-text-secondary" />
              {tool}
            </span>
          ))}
        </div>

        {expanded ? (
          <CardBody className="mt-3 space-y-2 rounded-lg border border-border bg-workspace/40 p-2.5 text-[11px]">
            <div>
              <p className="font-semibold text-text-main">Input Schema</p>
              <pre className="mt-1 overflow-x-auto text-text-secondary">
                {JSON.stringify(agent.input_schema, null, 2)}
              </pre>
            </div>
            <div>
              <p className="font-semibold text-text-main">Output Schema</p>
              <pre className="mt-1 overflow-x-auto text-text-secondary">
                {JSON.stringify(agent.output_schema, null, 2)}
              </pre>
            </div>
          </CardBody>
        ) : null}
      </div>

      <div className="mt-4 flex items-center justify-between border-t border-border pt-3">
        <button
          type="button"
          onClick={() => setExpanded((prev) => !prev)}
          className="inline-flex items-center gap-1 text-xs font-medium text-text-secondary hover:text-text-main"
        >
          {expanded ? (
            <>
              Hide Schemas <ChevronUp className="h-3.5 w-3.5" />
            </>
          ) : (
            <>
              Schemas & History <ChevronDown className="h-3.5 w-3.5" />
            </>
          )}
        </button>
        <Button
          size="sm"
          variant="outline"
          icon={<Play className="h-3.5 w-3.5" />}
          onClick={() => onRunAgent(agent.id)}
        >
          Execute
        </Button>
      </div>
    </Card>
  );
}

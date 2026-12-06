import { useState, type FormEvent } from 'react';
import { useMutation, useQuery } from '@tanstack/react-query';
import { useSearchParams } from 'react-router-dom';
import { BackendNotice, FilterDropdown } from '@/components/common';
import { DocumentPreview, EvidencePanel } from '@/components/documents';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { useWorkspace } from '@/hooks/useWorkspace';
import { documentsService, webResearchService } from '@/services/esgServices';
import type { WebResearchResult } from '@/types/esg';

export function EvidenceViewerPage() {
  const { selectedCompanyId, reportingYear } = useWorkspace();
  const [searchParams, setSearchParams] = useSearchParams();
  const selectedDocId = searchParams.get('doc') ?? '';
  const [anchorLabel, setAnchorLabel] = useState<string>('');
  const [sourceUrl, setSourceUrl] = useState('');
  const [scrapeResult, setScrapeResult] = useState<WebResearchResult | null>(null);
  const { notify } = useToast();

  const docsQuery = useQuery({
    queryKey: ['documents', selectedCompanyId],
    queryFn: () => documentsService.list(selectedCompanyId),
    enabled: Boolean(selectedCompanyId),
    retry: false,
  });

  const activeDoc =
    (docsQuery.data ?? []).find((d) => d.id === selectedDocId) ?? docsQuery.data?.[0] ?? null;

  const metricsQuery = useQuery({
    queryKey: ['document-metrics', activeDoc?.id],
    queryFn: () => documentsService.getExtractedMetrics(activeDoc!.id),
    enabled: Boolean(activeDoc?.id),
    retry: false,
  });

  const scrapeMutation = useMutation({
    mutationFn: () =>
      webResearchService.scrapePublicSources({
        company_id: selectedCompanyId,
        reporting_year: reportingYear,
        urls: [sourceUrl.trim()],
        max_pages: 3,
      }),
    onSuccess: (result) => {
      setScrapeResult(result);
      notify({
        type: 'success',
        title: 'Public source scraped',
        description: `${result.stored_evidence_count} new evidence blocks saved; ${result.duplicate_evidence_count} duplicates.`,
      });
    },
  });

  const handleScrape = (event: FormEvent<HTMLFormElement>) => {
    event.preventDefault();
    setScrapeResult(null);
    scrapeMutation.mutate();
  };

  return (
    <div className="space-y-6">
      <PageHeader
        title="05. Document Evidence Viewer"
        description="Split-screen verification between original sustainability source files and extracted ESG metrics."
        actions={
          <FilterDropdown
            ariaLabel="Select document to inspect"
            value={activeDoc?.id ?? ''}
            onChange={(val) => setSearchParams(val ? { doc: val } : {})}
            placeholder="Select Document"
            options={(docsQuery.data ?? []).map((d) => ({ value: d.id, label: d.filename }))}
          />
        }
      />

      {docsQuery.isError ? <BackendNotice onRetry={() => void docsQuery.refetch()} /> : null}

      <section className="rounded-xl border border-border bg-surface p-5">
        <h2 className="text-base font-semibold text-text-main">Research a public ESG source</h2>
        <p className="mt-1 text-sm text-text-secondary">
          Scrape a permitted public page, save source-linked evidence, and index it for retrieval.
          Robots.txt and per-host rate limits are respected.
        </p>
        <p className="mt-1 text-xs text-text-secondary">
          Static HTML only (JavaScript-rendered content is not executed); at most 1,000 text blocks
          are captured per page and truncation is reported.
        </p>
        <form className="mt-4 flex flex-col gap-3 sm:flex-row" onSubmit={handleScrape}>
          <label className="sr-only" htmlFor="public-esg-url">
            Public source URL
          </label>
          <input
            id="public-esg-url"
            className="min-w-0 flex-1 rounded-lg border border-border bg-white px-3 py-2 text-sm text-text-main"
            type="url"
            required
            maxLength={512}
            placeholder="https://example.com/sustainability"
            value={sourceUrl}
            onChange={(event) => setSourceUrl(event.target.value)}
          />
          <button
            className="rounded-lg bg-teal-700 px-4 py-2 text-sm font-semibold text-white disabled:opacity-60"
            type="submit"
            disabled={!selectedCompanyId || scrapeMutation.isPending}
          >
            {scrapeMutation.isPending ? 'Scraping…' : 'Scrape source'}
          </button>
        </form>
        {scrapeMutation.isError ? (
          <p className="mt-3 text-sm text-red-700" role="alert">
            {scrapeMutation.error.message}
          </p>
        ) : null}
        {scrapeResult ? (
          <div className="mt-4 space-y-3">
            {scrapeResult.sources.map((source) => (
              <article className="rounded-lg bg-slate-50 p-4" key={source.url}>
                <a
                  className="break-all text-sm font-medium text-teal-800 underline"
                  href={source.url}
                  target="_blank"
                  rel="noreferrer"
                >
                  {source.url}
                </a>
                <p className="mt-1 text-xs text-text-secondary">
                  Retrieved {new Date(source.retrieved_at).toLocaleString()} ·{' '}
                  {source.new_evidence_count} new evidence blocks · {source.text_blocks.length}/
                  {source.blocks_found} blocks captured
                </p>
                {source.blocks_truncated ? (
                  <p className="mt-2 text-sm text-amber-800" role="status">
                    This page exceeded the 1,000-block capture limit; the displayed evidence is
                    partial.
                  </p>
                ) : null}
                <ul className="mt-3 list-disc space-y-1 pl-5 text-sm text-text-main">
                  {source.text_blocks.slice(0, 5).map((text, index) => (
                    <li key={`${source.url}-${index}`}>{text}</li>
                  ))}
                </ul>
              </article>
            ))}
          </div>
        ) : null}
      </section>

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <DocumentPreview document={activeDoc} anchorLabel={anchorLabel} />
        <EvidencePanel
          metrics={metricsQuery.data ?? []}
          onFocusAnchor={(anchor) => setAnchorLabel(anchor)}
        />
      </div>
    </div>
  );
}

import { useState } from 'react';
import { useMutation } from '@tanstack/react-query';
import { Save } from 'lucide-react';
import { Button, Card, CardBody, CardHeader } from '@/components/common';
import { PageHeader } from '@/components/layout';
import { useToast } from '@/hooks/useToast';
import { reportingAdminService } from '@/services/esgServices';

export function SettingsPage() {
  const { notify } = useToast();
  const [llmProvider, setLlmProvider] = useState('gemini');
  const [llmModel, setLlmModel] = useState('gemini-2.5-flash');
  const [searchProvider, setSearchProvider] = useState('public_web');
  const [emissionSource, setEmissionSource] = useState('DEFRA / EPA / CEA 2024');
  const [storagePath, setStoragePath] = useState('./storage');
  const [chromaPath, setChromaPath] = useState('./vector_store/chroma');

  const saveMutation = useMutation({
    mutationFn: () =>
      reportingAdminService.saveSettings({
        llm_provider: llmProvider,
        llm_model: llmModel,
        search_provider: searchProvider,
        emission_factor_source: emissionSource,
        local_storage_dir: storagePath,
        chroma_persist_dir: chromaPath,
      }),
    onSuccess: () => notify({ type: 'success', title: 'Settings Saved' }),
    onError: (err: Error) =>
      notify({
        type: 'warning',
        title: 'Backend Settings Endpoint Offline',
        description: err.message,
      }),
  });

  return (
    <div className="space-y-6">
      <PageHeader
        title="18. Settings"
        description="Configure local LLM providers, web search rules, emission factor sources, and local storage paths."
        actions={
          <Button
            icon={<Save className="h-4 w-4" />}
            loading={saveMutation.isPending}
            onClick={() => saveMutation.mutate()}
          >
            Save Configuration
          </Button>
        }
      />

      <div className="grid grid-cols-1 gap-6 lg:grid-cols-2">
        <Card>
          <CardHeader
            title="AI & LLM Provider Configuration"
            subtitle="API keys stay in backend .env (never exposed in browser bundle)"
          />
          <CardBody className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-text-main">LLM Provider</label>
              <select
                value={llmProvider}
                onChange={(e) => setLlmProvider(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-border bg-card px-3 text-sm"
              >
                <option value="gemini">Google Gemini API</option>
                <option value="openai_compatible">Local OpenAI-Compatible Endpoint</option>
                <option value="disabled">Deterministic / Offline Mode</option>
              </select>
            </div>
            <div>
              <label className="block text-xs font-medium text-text-main">Model Identifier</label>
              <input
                value={llmModel}
                onChange={(e) => setLlmModel(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-text-main">Search Provider</label>
              <input
                value={searchProvider}
                onChange={(e) => setSearchProvider(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
              />
            </div>
          </CardBody>
        </Card>

        <Card>
          <CardHeader
            title="Local Storage & Emission Factors"
            subtitle="Local filesystem and persistent ChromaDB directories"
          />
          <CardBody className="space-y-4">
            <div>
              <label className="block text-xs font-medium text-text-main">
                Default Emission Factor Source
              </label>
              <input
                value={emissionSource}
                onChange={(e) => setEmissionSource(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-text-main">
                Local Document Storage Directory
              </label>
              <input
                value={storagePath}
                onChange={(e) => setStoragePath(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
              />
            </div>
            <div>
              <label className="block text-xs font-medium text-text-main">
                Persistent ChromaDB Directory
              </label>
              <input
                value={chromaPath}
                onChange={(e) => setChromaPath(e.target.value)}
                className="mt-1 h-9 w-full rounded-lg border border-border px-3 text-sm"
              />
            </div>
          </CardBody>
        </Card>
      </div>
    </div>
  );
}

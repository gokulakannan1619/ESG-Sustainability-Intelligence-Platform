import { render, screen } from '@testing-library/react';
import { describe, expect, it, vi } from 'vitest';
import { ApiClientError } from '@/services/apiClient';
import { authService } from '@/services/authService';
import App from './App';

describe('ESG Intelligence AI App', () => {
  it('requires an authenticated session before opening the workspace', async () => {
    vi.spyOn(authService, 'me').mockRejectedValue(new ApiClientError('Authentication required', 401));
    render(<App />);
    expect(
      await screen.findByRole('heading', { name: /Sign in to ESG Intelligence AI/i })
    ).toBeInTheDocument();
  });
});

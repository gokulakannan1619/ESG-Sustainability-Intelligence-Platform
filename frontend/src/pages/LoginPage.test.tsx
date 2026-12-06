import { render, screen } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { MemoryRouter, Route, Routes } from 'react-router-dom';
import { afterEach, describe, expect, it, vi } from 'vitest';
import { ApiClientError } from '@/services/apiClient';
import { authService } from '@/services/authService';
import { AuthProvider } from '@/contexts/AuthContext';
import { LoginPage } from './LoginPage';

function renderLoginPage() {
  return render(
    <AuthProvider>
      <MemoryRouter initialEntries={['/login']}>
        <Routes>
          <Route path="/login" element={<LoginPage />} />
          <Route path="/" element={<h1>Workspace Dashboard</h1>} />
        </Routes>
      </MemoryRouter>
    </AuthProvider>
  );
}

describe('LoginPage', () => {
  afterEach(() => {
    window.localStorage.clear();
    vi.restoreAllMocks();
  });

  it('authenticates using the cookie session and opens the workspace', async () => {
    const user = userEvent.setup();
    vi.spyOn(authService, 'me').mockRejectedValue(new ApiClientError('Authentication required', 401));
    const login = vi.spyOn(authService, 'login').mockResolvedValue({
      id: 'user-1',
      full_name: 'Local User',
      email: 'user@local.test',
      role: 'Administrator',
      company_access: [],
      active: true,
    });

    renderLoginPage();
    await user.type(screen.getByLabelText('Email address'), 'user@local.test');
    await user.type(screen.getByLabelText('Password'), 'LocalPassword123!');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('heading', { name: 'Workspace Dashboard' })).toBeInTheDocument();
    expect(login).toHaveBeenCalledWith({
      email: 'user@local.test',
      password: 'LocalPassword123!',
    });
    expect(window.localStorage.getItem('esg_access_token')).toBeNull();
  });

  it('shows the server authentication error without navigating away', async () => {
    const user = userEvent.setup();
    vi.spyOn(authService, 'me').mockRejectedValue(new ApiClientError('Authentication required', 401));
    vi.spyOn(authService, 'login').mockRejectedValue(
      new ApiClientError('Invalid email or password', 401)
    );

    renderLoginPage();
    await user.type(screen.getByLabelText('Email address'), 'user@local.test');
    await user.type(screen.getByLabelText('Password'), 'incorrect');
    await user.click(screen.getByRole('button', { name: 'Sign in' }));

    expect(await screen.findByRole('alert')).toHaveTextContent('Invalid email or password');
    expect(
      screen.getByRole('heading', { name: /Sign in to ESG Intelligence AI/i })
    ).toBeInTheDocument();
  });
});

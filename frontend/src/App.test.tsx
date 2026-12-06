import { render, screen } from '@testing-library/react';
import { describe, expect, it } from 'vitest';
import App from './App';

describe('ESG Intelligence AI App', () => {
  it('renders the Executive Overview Dashboard inside MainLayout', () => {
    render(<App />);
    expect(screen.getByText('ESG Intelligence AI')).toBeInTheDocument();
    expect(
      screen.getByRole('heading', { name: /01\. Executive Overview Dashboard/i })
    ).toBeInTheDocument();
  });
});

import { render, screen, waitFor } from '@testing-library/react';
import userEvent from '@testing-library/user-event';
import { ToastProvider } from '@/context/ToastContext';
import AccountPage from '@/pages/account';

jest.mock('@/lib/api', () => ({
  apiRequest: jest.fn(),
}));

jest.mock('next/router', () => ({
  useRouter: () => ({ push: jest.fn() }),
}));

jest.mock('@/context/AuthContext', () => ({
  useAuth: () => ({
    user: {
      user_id: '1',
      name: 'Test User',
      email: 'test@example.com',
      role: 'developer',
      status: 'active',
      github_username: 'testuser',
      github_identity_status: 'not_provided',
      created_at: new Date().toISOString(),
    },
  }),
}));

const { apiRequest } = jest.requireMock('@/lib/api');

describe('Account page', () => {
  beforeEach(() => {
    jest.resetAllMocks();
  });

  it('renders profile and sessions', async () => {
    apiRequest.mockImplementation((path) => {
      if (path === '/users/me') {
        return Promise.resolve({ name: 'Test User', email: 'test@example.com', github_username: 'testuser' });
      }
      if (path === '/users/me/sessions') {
        return Promise.resolve([{ session_id: '1', created_at: new Date().toISOString(), expires_at: new Date(Date.now() + 3600000).toISOString(), current: true }]);
      }
      return Promise.resolve();
    });

    render(
      <ToastProvider>
        <AccountPage />
      </ToastProvider>,
    );

    expect(await screen.findByText('Profile')).toBeInTheDocument();
    expect(await screen.findByDisplayValue('Test User')).toBeInTheDocument();
    expect(await screen.findByText('Active sessions')).toBeInTheDocument();
  });

  it('updates profile', async () => {
    apiRequest.mockResolvedValueOnce({ name: 'Test User', email: 'test@example.com', github_username: 'testuser' });
    apiRequest.mockResolvedValueOnce([{ session_id: '1', created_at: new Date().toISOString(), expires_at: new Date(Date.now() + 3600000).toISOString(), current: true }]);
    apiRequest.mockResolvedValueOnce({ name: 'Updated Name', email: 'test@example.com', github_username: 'updated' });

    render(
      <ToastProvider>
        <AccountPage />
      </ToastProvider>,
    );

    const input = await screen.findByDisplayValue('Test User');
    await userEvent.clear(input);
    await userEvent.type(input, 'Updated Name');
    await userEvent.click(await screen.findByText('Save profile'));

    await waitFor(() => {
      expect(apiRequest).toHaveBeenCalledWith('/users/me', expect.anything());
      expect(screen.getByDisplayValue('Updated Name')).toBeInTheDocument();
    });
  });
});

// Login for students (username = roll number) and admins.
import { useState } from 'react';
import { Link as RouterLink, Navigate, useLocation, useNavigate } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  IconButton,
  InputAdornment,
  Link,
  TextField,
  Typography,
} from '@mui/material';
import Visibility from '@mui/icons-material/Visibility';
import VisibilityOff from '@mui/icons-material/VisibilityOff';
import { useAuth } from '../../auth/AuthContext';
import { errorCode } from '../../api/client';

const MESSAGES = {
  invalid_credentials: 'Wrong username or password.',
  account_locked: 'Too many wrong attempts. The account is locked for 15 minutes.',
  account_deactivated: 'This account has been deactivated. Please contact the admin.',
  network: 'The server cannot be reached. Check your internet connection.',
};

export function AuthCard({ title, subtitle, children }) {
  return (
    <Box
      sx={{
        minHeight: '100vh',
        display: 'grid',
        placeItems: 'center',
        bgcolor: 'background.default',
        px: 2,
      }}
    >
      <Card sx={{ width: '100%', maxWidth: 420 }}>
        <CardContent sx={{ p: 4, display: 'grid', gap: 2.5 }}>
          <Box>
            <Typography variant="h5" sx={{ fontWeight: 700, color: 'primary.main' }}>
              IdeaScope
            </Typography>
            <Typography variant="body2" color="text.secondary">
              SSUET Software Engineering · Final Year Projects
            </Typography>
          </Box>
          <Box>
            <Typography variant="h6" sx={{ fontWeight: 600 }}>
              {title}
            </Typography>
            {subtitle && (
              <Typography variant="body2" color="text.secondary">
                {subtitle}
              </Typography>
            )}
          </Box>
          {children}
          <Typography variant="caption" color="text.secondary" sx={{ textAlign: 'center' }}>
            <Link component={RouterLink} to="/privacy" color="inherit">
              Privacy note
            </Link>
          </Typography>
        </CardContent>
      </Card>
    </Box>
  );
}

export default function Login() {
  const { user, signIn } = useAuth();
  const navigate = useNavigate();
  const location = useLocation();
  const [username, setUsername] = useState('');
  const [password, setPassword] = useState('');
  const [show, setShow] = useState(false);
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  if (user) return <Navigate to="/" replace />;

  const submit = async (event) => {
    event.preventDefault();
    setError('');
    setBusy(true);
    try {
      const signedIn = await signIn(username, password);
      const target = signedIn.must_change_password
        ? '/change-password'
        : location.state?.from || '/';
      navigate(target, { replace: true });
    } catch (e) {
      setError(MESSAGES[errorCode(e)] || 'Login failed. Please try again.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard title="Sign in" subtitle="Students use their roll number, for example 2023F-BSE-062.">
      <Box component="form" onSubmit={submit} sx={{ display: 'grid', gap: 2 }}>
        {error && <Alert severity="error">{error}</Alert>}
        <TextField
          id="username"
          label="Username or roll number"
          autoComplete="username"
          autoFocus
          required
          value={username}
          onChange={(e) => setUsername(e.target.value)}
        />
        <TextField
          id="password"
          label="Password"
          type={show ? 'text' : 'password'}
          autoComplete="current-password"
          required
          value={password}
          onChange={(e) => setPassword(e.target.value)}
          slotProps={{
            input: {
              endAdornment: (
                <InputAdornment position="end">
                  <IconButton
                    aria-label={show ? 'Hide password' : 'Show password'}
                    onClick={() => setShow(!show)}
                    edge="end"
                  >
                    {show ? <VisibilityOff /> : <Visibility />}
                  </IconButton>
                </InputAdornment>
              ),
            },
          }}
        />
        <Button type="submit" variant="contained" size="large" disabled={busy}>
          {busy ? 'Signing in…' : 'Sign in'}
        </Button>
        <Typography variant="caption" color="text.secondary">
          Forgot your password? Ask the FYP admin to reset it.
        </Typography>
      </Box>
    </AuthCard>
  );
}

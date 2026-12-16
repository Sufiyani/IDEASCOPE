// Login for students (username = roll number) and admins.
import { useState } from 'react';
import { Link as RouterLink, Navigate, useLocation, useNavigate } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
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
import Logo from '../../components/Logo';
import { TOKENS } from '../../theme';

const MESSAGES = {
  invalid_credentials: 'Wrong username or password.',
  account_locked: 'Too many wrong attempts. The account is locked for 15 minutes.',
  account_deactivated: 'This account has been deactivated. Please contact the admin.',
  network: 'The server cannot be reached. Check your internet connection.',
};

/** Tinted panel on the right of the pages before login (hidden on phones). Sizes grow with
 * the screen: clamp(smallest, grows with width, largest). */
export function AuthAside({ label, children }) {
  return (
    <Box
      component="aside"
      aria-label={label}
      sx={{
        display: { xs: 'none', md: 'flex' },
        flex: '1 1 480px',
        m: 2,
        borderRadius: 6,
        bgcolor: TOKENS.INDIGO_TINT,
        px: 'clamp(40px, 5vw, 96px)',
        py: 6,
        flexDirection: 'column',
        justifyContent: 'center',
      }}
    >
      {children}
    </Box>
  );
}

/** Big headline of a side panel; `highlight` is the part shown in the accent colour. */
export function AsideTitle({ children, highlight, after = '' }) {
  return (
    <Typography
      component="h2"
      sx={{
        fontSize: 'clamp(40px, 4.4vw, 84px)',
        lineHeight: 1.05,
        fontWeight: 700,
        letterSpacing: '-0.045em',
        color: '#1E1B4B',
      }}
    >
      {children}{' '}
      <Box component="span" sx={{ color: 'primary.main' }}>
        {highlight}
      </Box>
      {after}
    </Typography>
  );
}

export function AsideText({ children }) {
  return (
    <Typography
      sx={{
        fontSize: 'clamp(16px, 1.35vw, 22px)',
        lineHeight: 1.55,
        color: '#3F4150',
        maxWidth: '34em',
      }}
    >
      {children}
    </Typography>
  );
}

function LoginAside() {
  // what the app really does, in order; no sample numbers or project names
  const steps = [
    [
      '01',
      'Readiness report',
      'Similar past projects, and which of your features were already built.',
    ],
    ['02', 'AI suggestions', 'Features that make your idea different. You choose which to keep.'],
    ['03', 'Full SSUET proposal', 'Word and PDF in the official format, ready to submit.'],
  ];
  return (
    <AuthAside label="What IdeaScope does">
      {/* sizes grow with the screen: clamp(smallest, grows with width, largest) */}
      <Box sx={{ maxWidth: 760, display: 'grid', gap: 'clamp(20px, 2.4vw, 36px)' }}>
        <AsideTitle highlight="new enough" after="?">
          Is your FYP idea
        </AsideTitle>
        <AsideText>
          IdeaScope compares your idea with past SSUET projects, suggests how to make it stronger,
          and writes the complete proposal in the official format.
        </AsideText>
        <Box
          component="ol"
          sx={{
            m: 0,
            p: 0,
            listStyle: 'none',
            display: 'grid',
            gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
            borderTop: 1,
            borderColor: '#D5D8F5',
          }}
        >
          {steps.map(([n, title, text], i) => (
            <Box
              component="li"
              key={n}
              sx={{
                pt: 2.5,
                pb: 0.5,
                pl: i === 0 ? 0 : 'clamp(14px, 1.6vw, 28px)',
                pr: 'clamp(10px, 1.2vw, 20px)',
                borderLeft: i === 0 ? 0 : 1,
                borderColor: '#D5D8F5',
                display: 'grid',
                gap: 0.75,
                alignContent: 'start',
              }}
            >
              <Box
                component="span"
                sx={{
                  fontSize: 'clamp(14px, 1.1vw, 18px)',
                  fontWeight: 700,
                  color: 'primary.main',
                }}
              >
                {n}
              </Box>
              <Typography
                sx={{ fontSize: 'clamp(15px, 1.2vw, 20px)', fontWeight: 600, color: '#1E1B4B' }}
              >
                {title}
              </Typography>
              <Typography
                sx={{
                  fontSize: 'clamp(13px, 0.95vw, 15px)',
                  lineHeight: 1.5,
                  color: 'text.secondary',
                }}
              >
                {text}
              </Typography>
            </Box>
          ))}
        </Box>
      </Box>
    </AuthAside>
  );
}

/** Page layout before login: logo, the form in the middle, footer; `aside` on the right. */
export function AuthCard({ title, subtitle, children, aside = null }) {
  return (
    <Box sx={{ minHeight: '100vh', display: 'flex', bgcolor: 'background.paper' }}>
      <Box
        component="main"
        sx={{
          flex: '1 1 480px',
          minWidth: 0,
          display: 'flex',
          flexDirection: 'column',
          px: { xs: 3, sm: 6 },
          py: 4,
        }}
      >
        <Logo size={34} fontSize="1.1875rem" />
        <Box
          sx={{
            my: 'auto',
            py: 5,
            width: '100%',
            maxWidth: 380,
            alignSelf: 'center',
            display: 'grid',
            gap: 2.5,
          }}
        >
          <Box sx={{ display: 'grid', gap: 1 }}>
            <Typography
              component="h1"
              sx={{ fontSize: '1.875rem', fontWeight: 700, letterSpacing: '-0.03em' }}
            >
              {title}
            </Typography>
            {subtitle && (
              <Typography sx={{ fontSize: '0.9375rem', color: 'text.secondary' }}>
                {subtitle}
              </Typography>
            )}
          </Box>
          {children}
        </Box>
        <Box
          sx={{
            display: 'flex',
            flexWrap: 'wrap',
            justifyContent: 'space-between',
            gap: 1,
            fontSize: '0.8125rem',
            color: 'text.secondary',
          }}
        >
          <span>SSUET · Department of Software Engineering</span>
          <Link component={RouterLink} to="/privacy">
            Privacy note
          </Link>
        </Box>
      </Box>
      {aside}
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
    <AuthCard
      title="Welcome back"
      subtitle="Sign in to continue with your FYP proposal."
      aside={<LoginAside />}
    >
      <Box component="form" onSubmit={submit} sx={{ display: 'grid', gap: 2 }}>
        {error && <Alert severity="error">{error}</Alert>}
        <TextField
          id="username"
          label="Roll number or username"
          placeholder="2023F-BSE-101"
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
        <Typography sx={{ fontSize: '0.8125rem', lineHeight: 1.55, color: 'text.secondary' }}>
          First time here? Use the temporary password from your FYP admin; you set your own right
          after. Forgot it? Ask the FYP admin.
        </Typography>
      </Box>
    </AuthCard>
  );
}

// Login for students (username = roll number) and admins.
import { useState } from 'react';
import { Link as RouterLink, Navigate, useLocation, useNavigate } from 'react-router-dom';
import {
  Alert,
  Box,
  Button,
  Chip,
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

/** Example of what a student sees after analysis; a picture only, no real data. */
function ExampleReport() {
  const rows = [
    ['Lot Locator', 38, 'primary.main'],
    ['Campus Navigator', 25, 'primary.light'],
  ];
  return (
    <Box
      sx={{
        bgcolor: 'background.paper',
        borderRadius: 4,
        p: 2.5,
        maxWidth: 420,
        display: 'grid',
        gap: 1.75,
        boxShadow: '0 1px 2px rgba(30,27,75,0.06), 0 12px 32px rgba(79,70,229,0.12)',
      }}
    >
      <Box sx={{ display: 'flex', alignItems: 'center', justifyContent: 'space-between' }}>
        <Typography sx={{ fontSize: 14, fontWeight: 600 }}>Example readiness report</Typography>
        <Chip size="small" color="success" label="Safe" />
      </Box>
      <Box sx={{ display: 'flex', alignItems: 'baseline', gap: 0.75 }}>
        <Typography sx={{ fontSize: 40, fontWeight: 700, letterSpacing: '-0.03em', lineHeight: 1 }}>
          38
        </Typography>
        <Typography sx={{ fontSize: 14, color: 'text.secondary' }}>/ 100 similarity</Typography>
      </Box>
      <Box sx={{ display: 'grid', gap: 1 }}>
        {rows.map(([name, value, colour]) => (
          <Box
            key={name}
            sx={{
              display: 'grid',
              gridTemplateColumns: '130px minmax(0, 1fr) 30px',
              gap: 1.25,
              alignItems: 'center',
              fontSize: 13,
            }}
          >
            <span>{name}</span>
            <Box sx={{ height: 6, borderRadius: 3, bgcolor: TOKENS.INDIGO_TINT }}>
              <Box sx={{ width: `${value}%`, height: 6, borderRadius: 3, bgcolor: colour }} />
            </Box>
            <Box component="span" sx={{ color: 'text.secondary', textAlign: 'right' }}>
              {value}
            </Box>
          </Box>
        ))}
      </Box>
      <Box sx={{ display: 'flex', gap: 1, flexWrap: 'wrap' }}>
        <Chip size="small" label="5 AI suggestions" sx={{ borderRadius: 2, fontWeight: 500 }} />
        <Chip size="small" label="IoT · SDG 11" sx={{ borderRadius: 2, fontWeight: 500 }} />
      </Box>
    </Box>
  );
}

function LoginAside() {
  const steps = [
    ['01', 'Compare with past SSUET projects'],
    ['02', 'Pick AI suggestions'],
    ['03', 'Get the full SSUET proposal'],
  ];
  return (
    <Box
      component="aside"
      aria-label="What IdeaScope does"
      sx={{
        display: { xs: 'none', md: 'flex' },
        flex: '1 1 480px',
        m: 2,
        borderRadius: 6,
        bgcolor: TOKENS.INDIGO_TINT,
        px: 5.5,
        py: 6,
        flexDirection: 'column',
        justifyContent: 'center',
        gap: 3.5,
      }}
    >
      <Box sx={{ display: 'grid', gap: 1.25, maxWidth: 460 }}>
        <Box
          component="span"
          sx={{
            justifySelf: 'start',
            px: 1.5,
            py: 0.6,
            borderRadius: 999,
            bgcolor: 'background.paper',
            color: 'primary.dark',
            fontSize: 13,
            fontWeight: 600,
          }}
        >
          For SSUET final year projects
        </Box>
        <Typography
          component="h2"
          sx={{
            fontSize: 32,
            lineHeight: 1.2,
            fontWeight: 700,
            letterSpacing: '-0.03em',
            color: '#1E1B4B',
          }}
        >
          Know where your idea stands before the committee does.
        </Typography>
      </Box>
      <ExampleReport />
      <Box
        component="ol"
        sx={{
          m: 0,
          p: 0,
          listStyle: 'none',
          display: 'grid',
          gridTemplateColumns: 'repeat(3, minmax(0, 1fr))',
          gap: 1.5,
          maxWidth: 460,
          fontSize: 13,
          lineHeight: 1.45,
          color: '#312E81',
        }}
      >
        {steps.map(([n, text]) => (
          <li key={n}>
            <Box component="strong" sx={{ display: 'block', fontSize: 20, color: 'primary.main' }}>
              {n}
            </Box>
            {text}
          </li>
        ))}
      </Box>
    </Box>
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
        <Logo size={34} fontSize={19} />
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
              sx={{ fontSize: 30, fontWeight: 700, letterSpacing: '-0.03em' }}
            >
              {title}
            </Typography>
            {subtitle && (
              <Typography sx={{ fontSize: 15, color: 'text.secondary' }}>{subtitle}</Typography>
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
            fontSize: 13,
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
        <Typography sx={{ fontSize: 13, lineHeight: 1.55, color: 'text.secondary' }}>
          First time here? Use the temporary password from your FYP admin; you set your own right
          after. Forgot it? Ask the FYP admin.
        </Typography>
      </Box>
    </AuthCard>
  );
}

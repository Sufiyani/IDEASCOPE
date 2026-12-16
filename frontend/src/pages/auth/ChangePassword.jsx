// Change password. After the first login (temporary password) the backend allows
// nothing else, so ProtectedRoute sends the user here until it is done.
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, TextField, Typography } from '@mui/material';
import Check from '@mui/icons-material/Check';
import { useAuth } from '../../auth/AuthContext';
import { errorCode } from '../../api/client';
import { AsideText, AsideTitle, AuthAside, AuthCard } from './Login';
import { TOKENS } from '../../theme';

const MIN_CHARS = 8; // backend rule (schemas/auth.py PASSWORD_MIN_CHARS)
const MESSAGES = {
  wrong_current_password: 'The current password is wrong.',
  new_password_same_as_current: 'The new password must be different from the current one.',
  validation_error: `The new password must have at least ${MIN_CHARS} characters.`,
};

/** Right panel: why the password is changed and the rules the server checks. */
function PasswordAside({ forced }) {
  const rules = [
    `At least ${MIN_CHARS} characters`,
    forced ? 'Different from the temporary password' : 'Different from your current password',
    'Do not share it, not even with your group members',
  ];
  return (
    <AuthAside label="About your password">
      <Box sx={{ maxWidth: 760, display: 'grid', gap: 'clamp(20px, 2.4vw, 36px)' }}>
        {forced ? (
          <AsideTitle highlight="before you start.">One last step</AsideTitle>
        ) : (
          <AsideTitle highlight="safe.">Keep your account</AsideTitle>
        )}
        <AsideText>
          {forced
            ? 'Your FYP admin gave you a temporary password. Choose your own now, so only you can sign in to your account.'
            : 'Choose a new password that only you know.'}
        </AsideText>
        <Box
          component="ul"
          sx={{
            m: 0,
            p: 0,
            pt: 'clamp(16px, 1.8vw, 28px)',
            listStyle: 'none',
            display: 'grid',
            gap: 'clamp(12px, 1.2vw, 18px)',
            borderTop: 1,
            borderColor: '#D5D8F5',
          }}
        >
          {rules.map((rule) => (
            <Box
              component="li"
              key={rule}
              sx={{ display: 'flex', alignItems: 'center', gap: 1.75 }}
            >
              <Box
                sx={{
                  width: 'clamp(26px, 2vw, 34px)',
                  height: 'clamp(26px, 2vw, 34px)',
                  borderRadius: '50%',
                  bgcolor: 'background.paper',
                  color: 'primary.main',
                  display: 'grid',
                  placeItems: 'center',
                  flex: 'none',
                  border: `1px solid ${TOKENS.BORDER}`,
                }}
              >
                <Check sx={{ fontSize: 'clamp(15px, 1.2vw, 19px)' }} />
              </Box>
              <Typography
                sx={{ fontSize: 'clamp(15px, 1.2vw, 20px)', fontWeight: 500, color: '#1E1B4B' }}
              >
                {rule}
              </Typography>
            </Box>
          ))}
        </Box>
      </Box>
    </AuthAside>
  );
}

export default function ChangePassword() {
  const { user, updatePassword, signOut, tempPassword } = useAuth();
  const navigate = useNavigate();
  const [current, setCurrent] = useState('');
  const [next, setNext] = useState('');
  const [repeat, setRepeat] = useState('');
  const [error, setError] = useState('');
  const [busy, setBusy] = useState(false);

  const forced = user?.must_change_password;
  // right after a login with the temporary password we already know it
  const knownTemp = forced && tempPassword;
  const tooShort = next.length > 0 && next.length < MIN_CHARS;
  const mismatch = repeat.length > 0 && next !== repeat;

  const submit = async (event) => {
    event.preventDefault();
    if (tooShort || mismatch) return;
    setError('');
    setBusy(true);
    try {
      await updatePassword(knownTemp ? tempPassword : current, next);
      navigate('/', { replace: true });
    } catch (e) {
      setError(MESSAGES[errorCode(e)] || 'The password was not changed. Please try again.');
    } finally {
      setBusy(false);
    }
  };

  return (
    <AuthCard
      aside={<PasswordAside forced={forced} />}
      title="Change your password"
      subtitle={
        forced
          ? 'You signed in with a temporary password. Choose your own password to continue.'
          : 'Choose a new password.'
      }
    >
      <Box component="form" onSubmit={submit} sx={{ display: 'grid', gap: 2 }}>
        {error && <Alert severity="error">{error}</Alert>}
        {!knownTemp && (
          <TextField
            id="current-password"
            label={forced ? 'Temporary password' : 'Current password'}
            type="password"
            // a saved browser password must not land in the temporary-password box
            autoComplete={forced ? 'one-time-code' : 'current-password'}
            required
            value={current}
            onChange={(e) => setCurrent(e.target.value)}
            helperText={forced ? 'The password the admin gave you' : ' '}
          />
        )}
        <TextField
          id="new-password"
          label="New password"
          type="password"
          autoComplete="new-password"
          required
          value={next}
          onChange={(e) => setNext(e.target.value)}
          error={tooShort}
          helperText={`At least ${MIN_CHARS} characters`}
        />
        <TextField
          id="repeat-password"
          label="Repeat the new password"
          type="password"
          autoComplete="new-password"
          required
          value={repeat}
          onChange={(e) => setRepeat(e.target.value)}
          error={mismatch}
          helperText={mismatch ? 'The passwords do not match' : ' '}
        />
        <Button
          type="submit"
          variant="contained"
          size="large"
          disabled={busy || tooShort || mismatch}
        >
          {busy ? 'Saving…' : 'Save password'}
        </Button>
        {forced ? (
          <Button onClick={signOut} color="inherit">
            Sign out
          </Button>
        ) : (
          <Button onClick={() => navigate(-1)} color="inherit">
            Cancel
          </Button>
        )}
      </Box>
    </AuthCard>
  );
}

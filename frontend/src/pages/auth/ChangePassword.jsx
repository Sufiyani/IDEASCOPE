// Change password. After the first login (temporary password) the backend allows
// nothing else, so ProtectedRoute sends the user here until it is done.
import { useState } from 'react';
import { useNavigate } from 'react-router-dom';
import { Alert, Box, Button, TextField } from '@mui/material';
import { useAuth } from '../../auth/AuthContext';
import { errorCode } from '../../api/client';
import { AuthCard } from './Login';

const MIN_CHARS = 8; // backend rule (schemas/auth.py PASSWORD_MIN_CHARS)
const MESSAGES = {
  wrong_current_password: 'The current password is wrong.',
  new_password_same_as_current: 'The new password must be different from the current one.',
  validation_error: `The new password must have at least ${MIN_CHARS} characters.`,
};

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

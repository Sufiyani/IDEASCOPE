// Admin: yearly limits per category (primary category only) and per SDG, with how many
// accepted projects already use each, plus a one-line summary of the year's groups.
import { useCallback, useEffect, useState } from 'react';
import {
  Alert,
  Box,
  Button,
  Card,
  CardContent,
  Chip,
  LinearProgress,
  MenuItem,
  Table,
  TableBody,
  TableCell,
  TableContainer,
  TableHead,
  TableRow,
  TextField,
  Typography,
} from '@mui/material';
import { createQuota, getQuotaStatus, listQuotas, updateQuota } from '../../api/quotas';
import { getSettingValue } from '../../api/settings';
import { HIDE_ON_PHONE, PageHeader } from '../../components/FormFields';

const LEVEL = {
  ok: ['OK', 'success'],
  near_full: ['Nearly full', 'warning'],
  full: ['Full', 'error'],
  no_limit: ['No limit', 'default'],
};

function QuotaTable({ title, rows, idKey, label, limits, setLimit }) {
  return (
    <Card>
      <CardContent sx={{ display: 'grid', gap: 1 }}>
        <Typography variant="h6">{title}</Typography>
        <TableContainer>
          <Table size="small">
            <TableHead>
              <TableRow>
                <TableCell>{label}</TableCell>
                <TableCell align="right">Accepted</TableCell>
                <TableCell align="right" sx={{ width: { xs: 76, sm: 120 } }}>
                  Limit
                </TableCell>
                <TableCell align="right" sx={HIDE_ON_PHONE}>
                  Left
                </TableCell>
                <TableCell sx={HIDE_ON_PHONE}>State</TableCell>
              </TableRow>
            </TableHead>
            <TableBody>
              {rows.map((r) => {
                const [text, color] = LEVEL[r.level] || [r.level, 'default'];
                return (
                  <TableRow key={r[idKey]}>
                    <TableCell>
                      {idKey === 'sdg_number' ? `SDG ${r.sdg_number}: ${r.name}` : r.name}
                      {/* Phones hide the Left and State columns, so show both under the name. */}
                      <Box
                        sx={{
                          display: { xs: 'flex', sm: 'none' },
                          alignItems: 'center',
                          gap: 1,
                          mt: 0.5,
                        }}
                      >
                        <Chip size="small" variant="outlined" color={color} label={text} />
                        {r.remaining != null && (
                          <Typography variant="caption" color="text.secondary">
                            {r.remaining} left
                          </Typography>
                        )}
                      </Box>
                    </TableCell>
                    <TableCell align="right">{r.used}</TableCell>
                    <TableCell align="right">
                      <TextField
                        size="small"
                        type="number"
                        value={limits[r[idKey]] ?? ''}
                        onChange={(e) => setLimit(r[idKey], e.target.value)}
                        placeholder="—"
                        slotProps={{
                          htmlInput: { min: 0, max: 500, style: { textAlign: 'right' } },
                        }}
                        sx={{ width: { xs: 68, sm: 90 } }}
                      />
                    </TableCell>
                    <TableCell align="right" sx={HIDE_ON_PHONE}>
                      {r.remaining ?? '—'}
                    </TableCell>
                    <TableCell sx={HIDE_ON_PHONE}>
                      <Chip size="small" variant="outlined" color={color} label={text} />
                    </TableCell>
                  </TableRow>
                );
              })}
            </TableBody>
          </Table>
        </TableContainer>
      </CardContent>
    </Card>
  );
}

export default function Quotas() {
  const [year, setYear] = useState(null);
  const [status, setStatus] = useState(null);
  const [quotas, setQuotas] = useState([]);
  const [catLimits, setCatLimits] = useState({});
  const [sdgLimits, setSdgLimits] = useState({});
  const [error, setError] = useState('');
  const [notice, setNotice] = useState('');
  const [busy, setBusy] = useState(false);

  useEffect(() => {
    getSettingValue('academic_year', new Date().getFullYear()).then((y) => setYear(Number(y)));
  }, []);

  const load = useCallback(async () => {
    if (!year) return;
    try {
      const [s, q] = await Promise.all([getQuotaStatus(year), listQuotas({ year, limit: 100 })]);
      setStatus(s);
      setQuotas(q);
      setCatLimits(
        Object.fromEntries(
          s.categories.filter((c) => c.limit !== null).map((c) => [c.category_id, c.limit]),
        ),
      );
      setSdgLimits(
        Object.fromEntries(
          s.sdgs.filter((c) => c.limit !== null).map((c) => [c.sdg_number, c.limit]),
        ),
      );
    } catch {
      setError('The quotas could not be loaded.');
    }
  }, [year]);

  useEffect(() => {
    load();
  }, [load]);

  const save = async () => {
    setBusy(true);
    setError('');
    setNotice('');
    let changed = 0;
    try {
      const jobs = [];
      const plan = (kind, idKey, rows, limits) =>
        rows.forEach((r) => {
          const raw = limits[r[idKey]];
          if (raw === undefined || raw === '') return; // removing a limit is not supported
          const value = Number(raw);
          if (!Number.isInteger(value) || value < 0) return;
          const existing = quotas.find(
            (q) =>
              q.kind === kind &&
              (kind === 'category'
                ? q.category_id === r.category_id
                : q.sdg_number === r.sdg_number),
          );
          if (existing && existing.max_count === value) return;
          changed += 1;
          jobs.push(
            existing
              ? updateQuota(existing.id, value)
              : createQuota({ year, kind, max_count: value, [idKey]: r[idKey] }),
          );
        });
      plan('category', 'category_id', status.categories, catLimits);
      plan('sdg', 'sdg_number', status.sdgs, sdgLimits);
      await Promise.all(jobs);
      setNotice(changed ? `${changed} limit(s) saved.` : 'Nothing changed.');
      load();
    } catch {
      setError('Some limits could not be saved. Reload the page and try again.');
    } finally {
      setBusy(false);
    }
  };

  if (!status) return error ? <Alert severity="error">{error}</Alert> : <LinearProgress />;
  const s = status.summary;
  const thisYear = new Date().getFullYear();

  return (
    <Box sx={{ display: 'grid', gap: 2 }}>
      <PageHeader
        title="Quotas"
        subtitle="How many projects can be accepted per category and per SDG this year. Every SDG of an accepted project counts; only its primary category counts."
        actions={
          <TextField
            select
            size="small"
            label="Year"
            value={year}
            onChange={(e) => setYear(Number(e.target.value))}
          >
            {[thisYear + 1, thisYear, thisYear - 1, thisYear - 2].map((y) => (
              <MenuItem key={y} value={y}>
                {y}
              </MenuItem>
            ))}
          </TextField>
        }
      />
      <Card variant="outlined">
        <CardContent sx={{ display: 'flex', gap: 1, flexWrap: 'wrap', alignItems: 'center' }}>
          <Typography variant="subtitle2" sx={{ mr: 1 }}>
            {status.year}:
          </Typography>
          <Chip label={`${s.groups} groups`} />
          <Chip color="success" variant="outlined" label={`${s.accepted} accepted`} />
          <Chip color="info" variant="outlined" label={`${s.in_progress} in progress`} />
          <Chip color="error" variant="outlined" label={`${s.disapproved} disapproved`} />
          <Chip variant="outlined" label={`${s.no_proposal} without a proposal`} />
        </CardContent>
      </Card>
      {notice && (
        <Alert severity="success" onClose={() => setNotice('')}>
          {notice}
        </Alert>
      )}
      {error && <Alert severity="error">{error}</Alert>}
      <Box
        sx={{
          display: 'grid',
          gap: 2,
          gridTemplateColumns: { xs: 'minmax(0, 1fr)', xl: 'repeat(2, minmax(0, 1fr))' },
          alignItems: 'start',
        }}
      >
        <QuotaTable
          title="Categories"
          label="Category"
          rows={status.categories}
          idKey="category_id"
          limits={catLimits}
          setLimit={(id, v) => setCatLimits({ ...catLimits, [id]: v })}
        />
        <QuotaTable
          title="SDGs"
          label="SDG"
          rows={status.sdgs}
          idKey="sdg_number"
          limits={sdgLimits}
          setLimit={(id, v) => setSdgLimits({ ...sdgLimits, [id]: v })}
        />
      </Box>
      <Box sx={{ display: 'flex', justifyContent: 'flex-end', position: 'sticky', bottom: 16 }}>
        <Button variant="contained" size="large" onClick={save} disabled={busy}>
          Save limits for {status.year}
        </Button>
      </Box>
    </Box>
  );
}

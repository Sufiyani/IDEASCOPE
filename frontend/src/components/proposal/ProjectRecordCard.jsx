// The Project Record of an accepted proposal: the approved scope that the next phase
// (technical documents) starts from. Shown to the group and on the admin review page.
import { useEffect, useState } from 'react';
import { Box, Card, CardContent, Chip, Typography } from '@mui/material';
import VerifiedOutlined from '@mui/icons-material/VerifiedOutlined';
import { getProjectRecord } from '../../api/notifications';

export default function ProjectRecordCard({ proposalId, status }) {
  const [record, setRecord] = useState(null);

  useEffect(() => {
    if (!['accepted', 'accepted_with_modifications'].includes(status)) {
      setRecord(null);
      return;
    }
    getProjectRecord(proposalId)
      .then(setRecord)
      .catch(() => setRecord(null));
  }, [proposalId, status]);

  if (!record) return null;
  const s = record.approved_scope || {};
  return (
    <Card variant="outlined" sx={{ borderColor: 'success.main' }}>
      <CardContent sx={{ display: 'grid', gap: 1.25 }}>
        <Box sx={{ display: 'flex', alignItems: 'center', gap: 1, flexWrap: 'wrap' }}>
          <VerifiedOutlined color="success" />
          <Typography variant="h6">Project Record</Typography>
          <Chip size="small" color="success" variant="outlined" label="Approved scope saved" />
        </Box>
        <Typography variant="body2" color="text.secondary">
          The approved scope, kept for the next phase (technical documents). Saved{' '}
          {new Date(record.updated_at).toLocaleString()}
          {s.proposal_version ? ` · proposal version ${s.proposal_version}` : ''}.
        </Typography>
        <Typography variant="body2">
          {s.primary_category}
          {s.sdgs?.length ? ` · SDG ${s.sdgs.join(', ')}` : ''}
        </Typography>
        {s.features?.length > 0 && (
          <Box component="ul" sx={{ m: 0, pl: 2.5 }}>
            {s.features.map((f) => (
              <li key={f.title}>
                <Typography variant="body2">{f.title}</Typography>
              </li>
            ))}
          </Box>
        )}
        {record.conditions?.length > 0 && (
          <Typography variant="body2" color="warning.main">
            Conditions: {record.conditions.join('; ')}
          </Typography>
        )}
      </CardContent>
    </Card>
  );
}

// The logged-in student's group and its current (newest) proposal.
// state: 'loading' | 'no_group' | 'no_proposal' | 'ready' | 'error'
import { useCallback, useEffect, useState } from 'react';
import { getMyGroup } from '../api/groups';
import { listProposals } from '../api/proposals';
import { errorCode } from '../api/client';

export default function useMyProposal() {
  const [group, setGroup] = useState(null);
  const [proposal, setProposal] = useState(null);
  const [state, setState] = useState('loading');

  const reload = useCallback(async () => {
    setState('loading');
    try {
      const myGroup = await getMyGroup();
      setGroup(myGroup);
      const proposals = await listProposals(myGroup.id);
      const newest = [...proposals].sort(
        (a, b) => new Date(b.created_at) - new Date(a.created_at),
      )[0];
      setProposal(newest || null);
      setState(newest ? 'ready' : 'no_proposal');
    } catch (e) {
      setState(errorCode(e) === 'no_group' ? 'no_group' : 'error');
    }
  }, []);

  useEffect(() => {
    reload();
  }, [reload]);

  return { group, proposal, state, reload };
}

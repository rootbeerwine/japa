export function createState(snapshot) {
  return {
    beads: snapshot?.beads || 0,
    rounds: snapshot?.rounds || 0,
    totalCount: snapshot?.totalCount || 0,
    evidenceLog: snapshot?.evidenceLog || [],
    undoStack: snapshot?.undoStack || [],
    recentIncrementTimes: snapshot?.recentIncrementTimes || [],
    lastIncrementAt: snapshot?.lastIncrementAt || 0,
    listening: snapshot?.listening || false,
    sessionStartedAt: snapshot?.sessionStartedAt || 0,
    elapsedMs: snapshot?.elapsedMs || 0,
    sessionStartTotal: snapshot?.sessionStartTotal || 0,
  };
}

export function applyIncrement(state, count, source) {
  if (count <= 0) {
    return;
  }

  for (let i = 0; i < count; i += 1) {
    state.totalCount += 1;
    state.beads += 1;

    if (state.beads >= 108) {
      state.beads = 0;
      state.rounds += 1;
    }
  }

  state.undoStack.unshift({ count, source, at: Date.now() });
  state.undoStack = state.undoStack.slice(0, 5);
}

export function undoLast(state) {
  const action = state.undoStack.shift();
  if (!action) {
    return 0;
  }

  for (let i = 0; i < action.count; i += 1) {
    if (state.totalCount <= 0) {
      break;
    }

    state.totalCount -= 1;
    if (state.beads === 0 && state.rounds > 0) {
      state.rounds -= 1;
      state.beads = 107;
    } else if (state.beads > 0) {
      state.beads -= 1;
    }
  }

  return action.count;
}

export function toSnapshot(state) {
  return {
    beads: state.beads,
    rounds: state.rounds,
    totalCount: state.totalCount,
    evidenceLog: state.evidenceLog.slice(0, 200),
    undoStack: state.undoStack.slice(0, 5),
    recentIncrementTimes: state.recentIncrementTimes.slice(-120),
    lastIncrementAt: state.lastIncrementAt,
    listening: state.listening,
    sessionStartedAt: state.sessionStartedAt,
    elapsedMs: state.elapsedMs,
    sessionStartTotal: state.sessionStartTotal,
  };
}

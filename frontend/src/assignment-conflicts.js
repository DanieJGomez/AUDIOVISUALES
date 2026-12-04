const SEGMENTS = ['alabanza', 'predica'];
const SHARED_POSTS = new Set(['stage', 'lyrics']);

export function findAssignmentConflicts(assignments, roles) {
  const conflicts = [];

  for (const segment of SEGMENTS) {
    const assignedByPerson = new Map();
    for (const role of roles) {
      const rawPerson = assignments?.[segment]?.[role.id];
      if (typeof rawPerson !== 'string') continue;
      const person = rawPerson.trim().replace(/\s+/g, ' ');
      if (!person) continue;

      const key = person.normalize('NFKC').toLocaleLowerCase('es-CO');
      const previousRoles = assignedByPerson.get(key) || [];
      for (const previous of previousRoles) {
        const sharedPair = new Set([role.id, previous.id]);
        const isAllowedSharedPair = sharedPair.size === 2
          && [...sharedPair].every((post) => SHARED_POSTS.has(post));
        if (!isAllowedSharedPair) {
          conflicts.push({ person, firstRole: previous.name, secondRole: role.name, segment });
        }
      }

      previousRoles.push({ id: role.id, name: role.name });
      assignedByPerson.set(key, previousRoles);
    }
  }

  return conflicts;
}

export function findScheduleAssignmentConflicts(schedules, roles) {
  return schedules.flatMap(({ date, meeting, assignments }) =>
    findAssignmentConflicts(assignments, roles).map((conflict) => ({
      ...conflict,
      date,
      meeting,
    }))
  );
}

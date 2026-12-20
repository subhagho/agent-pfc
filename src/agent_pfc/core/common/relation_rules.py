"""Which combinations of relationship types and groups are valid.

No rule is written yet: validity at creation is a requirement still marked
Proposed. The rules live apart from the word because they will change. This
module imports `relations`; `relations` never imports this module.
"""

from agent_pfc.core.common.relations import RelationGroup, RelationType

# Imported to fix the direction. The rules written here will use them.
__all__ = ["RelationGroup", "RelationType"]

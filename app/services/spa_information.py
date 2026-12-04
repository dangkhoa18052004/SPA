"""Public locations come from active admin branches and their configured map point."""
import math
from urllib.parse import urlencode
from ..operations_models import Branch, BranchGeoPolicy


def public_locations():
    branches = Branch.query.filter_by(active=True).order_by(Branch.id).all()
    if not branches:
        return []
    latest = {}
    for policy in BranchGeoPolicy.query.filter(BranchGeoPolicy.branch_id.in_([b.id for b in branches])).order_by(BranchGeoPolicy.version.desc()).all():
        latest.setdefault(policy.branch_id, policy.settings or {})
    locations = []
    for branch in branches:
        address = branch.address.strip()
        query = address or branch.name
        settings = latest.get(branch.id, {})
        try:
            latitude, longitude = float(settings['latitude']), float(settings['longitude'])
            if math.isfinite(latitude) and math.isfinite(longitude) and -90 <= latitude <= 90 and -180 <= longitude <= 180:
                query = f'{latitude:.8f},{longitude:.8f}'
        except (KeyError, TypeError, ValueError):
            pass
        locations.append(dict(id=branch.id, name=branch.name, address=address,
            map_url='https://www.google.com/maps/search/?' + urlencode({'api': 1, 'query': query}),
            map_embed_url='https://www.google.com/maps?' + urlencode({'q': query, 'z': 17, 'output': 'embed', 'hl': 'vi'}),
            phone='0387829152', phone_display='038 782 9152', hours='09:00–18:00'))
    return locations

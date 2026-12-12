"""Optional independent checks of a single indexed shell. Never repair input."""
from importlib.metadata import version
import math

import numpy as np


def verify(vertices, faces, reference):
    try:
        import manifold3d as m
        import trimesh
        from scipy.sparse import csr_array
        from scipy.sparse.csgraph import connected_components
    except ImportError as exc:
        raise ValueError('Run ./install.sh --engineering to enable cross-checks') from exc

    # The common index merges only bit-equivalent coordinates (including signed zero).
    # Subtract a local origin before floating point volume integration.
    points = vertices - vertices[0]
    surface = trimesh.Trimesh(vertices=points, faces=faces, process=False, validate=False)
    if not surface.is_watertight or not surface.is_winding_consistent:
        raise ValueError('Trimesh found an open or inconsistently wound surface')
    i, j = surface.face_adjacency.T
    adjacency = csr_array((np.ones(len(i),dtype=bool),(i,j)),shape=(len(faces),len(faces)))
    shells = connected_components(adjacency, directed=False, return_labels=False)
    if shells != 1 or shells != reference['shells']:
        raise ValueError('SciPy face connectivity disagrees with the single-shell requirement')
    solid = m.Manifold(m.Mesh64(points, faces.astype(np.uint64)))
    if solid.status() != m.Error.NoError or solid.is_empty():
        raise ValueError(f'Manifold3D rejected the indexed surface: {solid.status()}')
    if solid.num_tri() != len(faces) or len(faces) != reference['triangles']:
        raise ValueError('Triangle count changed during independent validation')
    genus = int(solid.genus())
    if 2-2*genus != surface.euler_number:
        raise ValueError('Trimesh and Manifold3D disagree on surface topology')
    volumes = dict(trimesh=float(surface.volume), manifold3d=float(solid.volume()))
    expected = reference['signed_mm3']
    if not all(v > 0 and math.isclose(v, expected, rel_tol=1e-8, abs_tol=1e-7)
               for v in volumes.values()):
        raise ValueError('Independent volume measurements disagree')
    return dict(versions={k:version(k) for k in ('trimesh','scipy','manifold3d','numpy')},
                volumes_mm3=volumes, shells=int(shells), genus=genus,
                euler_number=int(surface.euler_number), triangles=len(faces),
                scope='Connectivity, winding, genus and volume only. Self-intersections remain unchecked.')

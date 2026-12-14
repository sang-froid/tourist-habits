"""PrefixSpan (Pei et al., 2001) sur les séjours ordonnés par mois.

Un élément = les lieux d'un même mois. Un motif est un tuple d'éléments : ((3,), (6,)) = 3 puis 6 un mois suivant.
"""


def prefixspan(sequences, minsup):
    """{motif: support}. La base projetée garde, par séquence, l'indice où se termine le préfixe."""
    out = {}

    def etendre(motif, projetee):
        dernier = set(motif[-1]) if motif else set()
        s_ext, i_ext = {}, {}
        for sid, k in projetee:
            seq = sequences[sid]
            vus_s, vus_i = set(), set()
            for j in range(k + 1, len(seq)):
                vus_s |= seq[j]
            if motif:
                for j in range(k, len(seq)):
                    if dernier <= seq[j]:
                        vus_i |= {x for x in seq[j] if x > max(dernier)}
            for x in vus_s:
                s_ext.setdefault(x, []).append(sid)
            for x in vus_i:
                i_ext.setdefault(x, []).append(sid)
        position = dict(projetee)
        for x, sids in sorted(i_ext.items()):
            if len(sids) >= minsup:
                elem = tuple(sorted(dernier | {x}))
                nouveau = motif[:-1] + (elem,)
                out[nouveau] = len(sids)
                proj = [(sid, next(j for j in range(position[sid], len(sequences[sid]))
                                   if set(elem) <= sequences[sid][j])) for sid in sids]
                etendre(nouveau, proj)
        for x, sids in sorted(s_ext.items()):
            if len(sids) >= minsup:
                nouveau = motif + ((x,),)
                out[nouveau] = len(sids)
                proj = [(sid, next(j for j in range(position[sid] + 1, len(sequences[sid]))
                                   if x in sequences[sid][j])) for sid in sids]
                etendre(nouveau, proj)

    etendre((), [(sid, -1) for sid in range(len(sequences))])
    return out


def contient(seq, motif):
    """La séquence contient-elle le motif, dans l'ordre ?"""
    j = 0
    for e in seq:
        if j < len(motif) and set(motif[j]) <= e:
            j += 1
    return j == len(motif)


def motifs_multi_mois(motifs, depart=None):
    """Motifs sur au moins deux mois, par support décroissant (avec depart : ceux qui le contiennent)."""
    garde = [(m, s) for m, s in motifs.items() if len(m) >= 2 and (depart is None or any(depart in e for e in m))]
    return sorted(garde, key=lambda p: (-p[1], -sum(map(len, p[0])), p[0]))

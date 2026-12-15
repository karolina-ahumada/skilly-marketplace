from django.core.paginator import Paginator
from django.db.models import Q

POR_PAGINA = 10


def listar(request, queryset, campos_busqueda=()):
    """
    Busca (?q=) y pagina (?page=) un queryset. Devuelve lo que necesitan los
    templates: page_obj, q y con_buscador.
    El queryset debe venir ordenado para que la paginación sea estable.
    """
    q = request.GET.get('q', '').strip()
    if q and campos_busqueda:
        filtro = Q()
        for campo in campos_busqueda:
            filtro |= Q(**{f'{campo}__icontains': q})
        queryset = queryset.filter(filtro)

    page_obj = Paginator(queryset, POR_PAGINA).get_page(request.GET.get('page'))
    return {'page_obj': page_obj, 'q': q, 'con_buscador': bool(campos_busqueda)}

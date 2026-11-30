from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib import messages
from .models import Community, CommunityMembership, CommunityAnnouncement
from listings.models import Item


def community_list_view(request):
    communities = Community.objects.all().prefetch_related('members', 'items')
    return render(request, 'communities/list.html', {
        'communities': communities,
    })


def community_detail_view(request, slug):
    community = get_object_or_404(
        Community.objects.prefetch_related('members', 'announcements'),
        slug=slug
    )
    items = community.items.filter(is_available=True, is_paused=False).select_related('owner', 'category')
    
    is_member = False
    is_admin = False
    if request.user.is_authenticated:
        membership = CommunityMembership.objects.filter(community=community, user=request.user).first()
        if membership:
            is_member = True
            is_admin = (membership.role == 'admin')

    memberships = community.memberships.select_related('user').order_by('-joined_at')

    return render(request, 'communities/detail.html', {
        'community': community,
        'items': items,
        'memberships': memberships,
        'is_member': is_member,
        'is_admin': is_admin,
        'announcements': community.announcements.all()[:5],
    })


@login_required
def community_join_toggle_view(request, slug):
    community = get_object_or_404(Community, slug=slug)
    membership = CommunityMembership.objects.filter(community=community, user=request.user).first()
    
    if membership:
        membership.delete()
        messages.info(request, f"You left '{community.name}'.")
    else:
        CommunityMembership.objects.create(community=community, user=request.user, role='member')
        messages.success(request, f"Welcome to '{community.name}'! You can now share items with members.")

    return redirect('communities:detail', slug=community.slug)


@login_required
def community_create_view(request):
    if request.method == 'POST':
        name = request.POST.get('name', '').strip()
        description = request.POST.get('description', '').strip()
        community_type = request.POST.get('community_type', 'college')
        location = request.POST.get('location', 'LPU Campus').strip()

        if not name or not description:
            messages.error(request, "Please provide a name and description for your community.")
            return render(request, 'communities/create.html')

        community = Community.objects.create(
            name=name,
            description=description,
            community_type=community_type,
            location=location,
            creator=request.user
        )
        # Add creator as admin
        CommunityMembership.objects.create(community=community, user=request.user, role='admin')

        messages.success(request, f"Circle '{community.name}' created successfully!")
        return redirect('communities:detail', slug=community.slug)

    return render(request, 'communities/create.html')


@login_required
def my_communities_view(request):
    joined = request.user.joined_communities.all().prefetch_related('members', 'items')
    return render(request, 'communities/my_communities.html', {
        'active_tab': 'communities',
        'communities': joined,
    })

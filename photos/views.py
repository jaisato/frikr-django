# -*- coding: utf-8 -*-
from __future__ import unicode_literals

from django.contrib.auth.decorators import login_required
from django.shortcuts import render, redirect
from django.http import HttpResponseNotFound
from django.urls import reverse
from django.utils.decorators import method_decorator

from photos.forms import PhotoForm
from photos.models import Photo, PUBLIC
from django.core.paginator import Paginator
from django.views.generic import View, ListView
from django.db.models import Q

# Photos per page on the HTML listings, the same page size the API uses
# (REST_FRAMEWORK['PAGE_SIZE']).
PHOTOS_PER_PAGE = 10


class PhotosQuerySet(object):

	def get_photos_queryset(self, request):
		if request.user.is_anonymous:
			photos = Photo.objects.filter(visibility=PUBLIC)
		elif request.user.is_superuser:
			photos = Photo.objects.all()
		else:
			photos = Photo.objects.filter(Q(owner=request.user) | Q(visibility=PUBLIC))

		# A stable order is what makes PhotoListAPI's page numbers mean
		# anything: without it the database may return rows in a different
		# order on each query, so a photo can appear on two pages or on none
		# (DRF warns with UnorderedObjectListWarning). Newest first, with the
		# primary key breaking ties between photos saved in the same instant.
		return photos.order_by('-created_at', '-pk')


class HomeView(View):
	def get(self, request):
		"""
		Shows the photo homepage
		:param request:
		:return:
		"""
		photos = Photo.objects.filter(visibility=PUBLIC).order_by('-created_at')

		photosView = []
		for photo in photos[:5]:
			photoData = {"id": photo.pk, "name": photo.name, "url": photo.url, "description": photo.description}
			photosView.append(photoData)

		return render(request, 'photos/home.html', {"last_photos": photosView})


class DetailView(View, PhotosQuerySet):
	def get(self, request, id):
		"""
		Renders Photo detail page
		:param request:
		:param id:
		:return:
		"""
		"""
		try:
			photo = Photo.objects.get(pk=id)
		except Photo.DoesNotExist:
			photo = None
		except Photo.MultipleObjects:
			photo = photo[0]
		"""
		photos = self.get_photos_queryset(request).filter(pk=id).select_related('owner')
		if len(photos) == 1:
			photo = photos[0]
		else:
			photo = None

		if photo is not None:
			return render(request, 'photos/detail.html', {"photo": photo})
		else:
			return HttpResponseNotFound("Photo {0} not found".format(id))


class CreateView(View):

	@method_decorator(login_required())
	def get(self, request):
		"""
		Renders a form to create a new photo
		:param request:
		:return:
		"""
		context = {
			'form': PhotoForm(),
			'saved_photo_url': self.saved_photo_url(request)
		}
		return render(request, 'photos/new_photo.html', context)

	@method_decorator(login_required())
	def post(self, request):
		"""
		Creates new photo from form model
		:param request:
		:return:
		"""
		photo_with_owner = Photo()
		photo_with_owner.owner = request.user
		form = PhotoForm(request.POST, instance=photo_with_owner)

		if form.is_valid():
			photo = form.save() # genera el objeto del formulario, lo guarda en BD y lo devuelve
			# Post/Redirect/Get. The page used to be rendered straight from the
			# POST, with the form still bound to the data just saved: pressing
			# "Crear Foto" again, or reloading the page and accepting the
			# browser's resubmit prompt, sent the same POST and saved the same
			# photo a second time. After the redirect the form is empty and a
			# reload is a plain GET.
			return redirect('{0}?saved={1}'.format(reverse('photo_create'), photo.pk))

		return render(request, 'photos/new_photo.html', {'form': form})

	@staticmethod
	def saved_photo_url(request):
		"""
		The link for the success message after a redirect from post(), or None.

		?saved= comes from the query string, so it is only trusted to name one
		of the user's own photos: anything else - another user's photo, a value
		that is not a number - shows no message rather than claiming a save
		that did not happen. The template builds the <a> from this URL, so
		autoescaping stays on (the message used to go through |safe).
		"""
		try:
			photo_id = int(request.GET.get('saved', ''))
		except ValueError:
			return None

		if not Photo.objects.filter(pk=photo_id, owner=request.user).exists():
			return None

		return reverse('photo_detail', args=[photo_id])


class PhotoListView(View, PhotosQuerySet):

	def get(self, request):
		"""
		- List all public photos if user is anonymous
		- List all public and owned photos of authenticated user
		- List all photos if authenticated user is administrator
		:param request: HttpRequest
		:return: HttpResponse
		"""
		# One page at a time. The view used to walk the whole queryset - every
		# public photo, for an anonymous visitor - building a dict and an <img>
		# for each on every request, so the cost of one GET /photos grew with
		# the table and anyone could make the server pay it as often as they
		# liked; the API listing was paginated from the start. get_page() never
		# fails on ?page=: a value that is not a number gives the first page and
		# one out of range the last, instead of an error.
		page = Paginator(self.get_photos_queryset(request), PHOTOS_PER_PAGE).get_page(request.GET.get('page'))
		photosView = []
		for photo in page:
			photoData = {"id": photo.pk, "name": photo.name, "url": photo.url, "description": photo.description}
			photosView.append(photoData)

		return render(request, 'photos/photos_list.html', {"photos_list": photosView, "page_obj": page})


class UserPhotoListView(ListView):
	"""
	List of user photos (using generic view ListView)
	"""
	model = Photo
	template_name = 'photos/user_photos.html'
	context_object_name = 'user_photos'
	# Paginated like /photos, and for the same reason: the list used to be
	# every photo the user had ever added, in no particular order - and
	# without an order the pages could overlap.
	paginate_by = PHOTOS_PER_PAGE
	ordering = ('-created_at', '-pk')

	def get_queryset(self):
		qs = super(UserPhotoListView, self).get_queryset()
		return qs.filter(owner=self.request.user)

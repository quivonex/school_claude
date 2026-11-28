from django.urls import path
from . import views
from django.urls import path
from . import views 

urlpatterns = [
    path('category/create/', views.CreateCategoryView.as_view(), name='create_category'),
    path('category/update/', views.UpdateCategoryView.as_view(), name='update_category'),
    path('category/get-by-id/', views.GetCategoryByIdView.as_view(), name='get_category_by_id'),
    path('category/get-by-school/', views.GetCategoriesBySchoolView.as_view(), name='get_categories_by_school'),
    path('category/delete/', views.SoftDeleteCategoryView.as_view(), name='delete_category'),

    path('book/create/', views.CreateBookView.as_view(), name='create_book'),
    path('book/update/', views.UpdateBookView.as_view(), name='update_book'),
    path('book/get-by-id/', views.GetBookByIdView.as_view(), name='get_book_by_id'),
    path('book/get-by-school/', views.GetBooksBySchoolView.as_view(), name='get_books_by_school'),
    path('book/delete/', views.SoftDeleteBookView.as_view(), name='delete_book'),
    path('book/filter/', views.BookFilterView.as_view()),



# BookFilterView
    path('issue/create/', views.CreateIssueView.as_view(), name='create_issue'),
    path('issue/update/', views.UpdateIssueView.as_view(), name='update_issue'),
    path('issue/get-by-id/', views.GetIssueByIdView.as_view(), name='get_issue_by_id'),
    path('issue/get-by-school/', views.GetIssuesBySchoolView.as_view(), name='get_issues_by_school'),
    path('issue/delete/', views.SoftDeleteIssueView.as_view(), name='delete_issue'),
    path('issue_filter/', views.IssueFilterView.as_view()),

    # IssueFilterView
]

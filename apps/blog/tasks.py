from celery import shared_task

from django.core.mail import send_mail

from apps.blog.models import Comment

NEW_COMMENT_SUBJECT = 'New comment on "{title}"'
NEW_COMMENT_MESSAGE = "{name} wrote a comment on your post:\n\n{body}"


@shared_task
def send_new_comment_email(comment_id: int) -> None:
    """Send an email to the author of the post about a new comment."""
    # One query: the comment + its author + the post + the author of the post.
    comment = Comment.objects.select_related("author", "post__author").filter(pk=comment_id).first()
    if comment is None:  # the comment was deleted before the worker took the task
        return

    post = comment.post
    if post.author_id == comment.author_id:  # a comment on your own post: no email
        return

    send_mail(
        subject=NEW_COMMENT_SUBJECT.format(title=post.title),
        message=NEW_COMMENT_MESSAGE.format(name=comment.author.get_full_name(), body=comment.body),
        from_email=None,  # None -> DEFAULT_FROM_EMAIL
        recipient_list=[post.author.email],
    )

# This is an auto-generated Django model module.
# You'll have to do the following manually to clean this up:
#   * Rearrange models' order
#   * Make sure each model has one field with primary_key=True
#   * Make sure each ForeignKey and OneToOneField has `on_delete` set to the desired behavior
#   * Remove `managed = False` lines if you wish to allow Django to create, modify, and delete the table
# Feel free to rename the models, but don't rename db_table values or field names.
from django.db import models


class WpActionschedulerActions(models.Model):
    action_id = models.BigAutoField(primary_key=True)
    hook = models.CharField(max_length=191)
    status = models.CharField(max_length=20)
    scheduled_date_gmt = models.DateTimeField(blank=True, null=True)
    scheduled_date_local = models.DateTimeField(blank=True, null=True)
    priority = models.PositiveIntegerField()
    args = models.CharField(max_length=191, blank=True, null=True)
    schedule = models.TextField(blank=True, null=True)
    group_id = models.PositiveBigIntegerField()
    attempts = models.IntegerField()
    last_attempt_gmt = models.DateTimeField(blank=True, null=True)
    last_attempt_local = models.DateTimeField(blank=True, null=True)
    claim_id = models.PositiveBigIntegerField()
    extended_args = models.CharField(max_length=8000, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_actionscheduler_actions'


class WpActionschedulerClaims(models.Model):
    claim_id = models.BigAutoField(primary_key=True)
    date_created_gmt = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_actionscheduler_claims'


class WpActionschedulerGroups(models.Model):
    group_id = models.BigAutoField(primary_key=True)
    slug = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'wp_actionscheduler_groups'


class WpActionschedulerLogs(models.Model):
    log_id = models.BigAutoField(primary_key=True)
    action_id = models.PositiveBigIntegerField()
    message = models.TextField()
    log_date_gmt = models.DateTimeField(blank=True, null=True)
    log_date_local = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_actionscheduler_logs'


class WpCommentmeta(models.Model):
    meta_id = models.BigAutoField(primary_key=True)
    comment_id = models.PositiveBigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_commentmeta'


class WpComments(models.Model):
    comment_id = models.BigAutoField(db_column='comment_ID', primary_key=True)  # Field name made lowercase.
    comment_post_id = models.PositiveBigIntegerField(db_column='comment_post_ID')  # Field name made lowercase.
    comment_author = models.TextField()
    comment_author_email = models.CharField(max_length=100)
    comment_author_url = models.CharField(max_length=200)
    comment_author_ip = models.CharField(db_column='comment_author_IP', max_length=100)  # Field name made lowercase.
    comment_date = models.DateTimeField()
    comment_date_gmt = models.DateTimeField()
    comment_content = models.TextField()
    comment_karma = models.IntegerField()
    comment_approved = models.CharField(max_length=20)
    comment_agent = models.CharField(max_length=255)
    comment_type = models.CharField(max_length=20)
    comment_parent = models.PositiveBigIntegerField()
    user_id = models.PositiveBigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_comments'


class WpEEvents(models.Model):
    id = models.BigAutoField(primary_key=True)
    event_data = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_e_events'


class WpENotes(models.Model):
    id = models.BigAutoField(primary_key=True)
    route_url = models.TextField(blank=True, null=True, db_comment='Clean url where the note was created.')
    route_title = models.CharField(max_length=255, blank=True, null=True)
    route_post_id = models.PositiveBigIntegerField(blank=True, null=True, db_comment='The post id of the route that the note was created on.')
    post_id = models.PositiveBigIntegerField(blank=True, null=True)
    element_id = models.CharField(max_length=60, blank=True, null=True, db_comment='The Elementor element ID the note is attached to.')
    parent_id = models.PositiveBigIntegerField()
    author_id = models.PositiveBigIntegerField(blank=True, null=True)
    author_display_name = models.CharField(max_length=250, blank=True, null=True, db_comment='Save the author name when the author was deleted.')
    status = models.CharField(max_length=20)
    position = models.TextField(blank=True, null=True, db_comment='A JSON string that represents the position of the note inside the element in percentages. e.g. {x:10, y:15}')
    content = models.TextField(blank=True, null=True)
    is_resolved = models.IntegerField()
    is_public = models.IntegerField()
    last_activity_at = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_e_notes'


class WpENotesUsersRelations(models.Model):
    id = models.BigAutoField(primary_key=True)
    type = models.CharField(max_length=60, db_comment='The relation type between user and note (e.g mention, watch, read).')
    note_id = models.PositiveBigIntegerField()
    user_id = models.PositiveBigIntegerField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_e_notes_users_relations'


class WpESubmissions(models.Model):
    id = models.BigAutoField(primary_key=True)
    type = models.CharField(max_length=60, blank=True, null=True)
    hash_id = models.CharField(unique=True, max_length=60)
    main_meta_id = models.PositiveBigIntegerField(db_comment='Id of main field. to represent the main meta field')
    post_id = models.PositiveBigIntegerField()
    referer = models.CharField(max_length=500)
    referer_title = models.CharField(max_length=300, blank=True, null=True)
    element_id = models.CharField(max_length=20)
    form_name = models.CharField(max_length=60)
    campaign_id = models.PositiveBigIntegerField()
    user_id = models.PositiveBigIntegerField(blank=True, null=True)
    user_ip = models.CharField(max_length=46)
    user_agent = models.TextField()
    actions_count = models.IntegerField(blank=True, null=True)
    actions_succeeded_count = models.IntegerField(blank=True, null=True)
    status = models.CharField(max_length=20)
    is_read = models.IntegerField()
    meta = models.TextField(blank=True, null=True)
    created_at_gmt = models.DateTimeField()
    updated_at_gmt = models.DateTimeField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_e_submissions'


class WpESubmissionsActionsLog(models.Model):
    id = models.BigAutoField(primary_key=True)
    submission_id = models.PositiveBigIntegerField()
    action_name = models.CharField(max_length=60)
    action_label = models.CharField(max_length=60, blank=True, null=True)
    status = models.CharField(max_length=20)
    log = models.TextField(blank=True, null=True)
    created_at_gmt = models.DateTimeField()
    updated_at_gmt = models.DateTimeField()
    created_at = models.DateTimeField()
    updated_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_e_submissions_actions_log'


class WpESubmissionsValues(models.Model):
    id = models.BigAutoField(primary_key=True)
    submission_id = models.PositiveBigIntegerField()
    key = models.CharField(max_length=60, blank=True, null=True)
    value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_e_submissions_values'


class WpLinks(models.Model):
    link_id = models.BigAutoField(primary_key=True)
    link_url = models.CharField(max_length=255)
    link_name = models.CharField(max_length=255)
    link_image = models.CharField(max_length=255)
    link_target = models.CharField(max_length=25)
    link_description = models.CharField(max_length=255)
    link_visible = models.CharField(max_length=20)
    link_owner = models.PositiveBigIntegerField()
    link_rating = models.IntegerField()
    link_updated = models.DateTimeField()
    link_rel = models.CharField(max_length=255)
    link_notes = models.TextField()
    link_rss = models.CharField(max_length=255)

    class Meta:
        managed = False
        db_table = 'wp_links'


class WpLitespeedUrl(models.Model):
    id = models.BigAutoField(primary_key=True)
    url = models.CharField(unique=True, max_length=500)
    cache_tags = models.CharField(max_length=1000)

    class Meta:
        managed = False
        db_table = 'wp_litespeed_url'


class WpLitespeedUrlFile(models.Model):
    id = models.BigAutoField(primary_key=True)
    url_id = models.BigIntegerField()
    vary = models.CharField(max_length=32, db_collation='utf8mb4_unicode_ci', db_comment='md5 of final vary')
    filename = models.CharField(max_length=32, db_collation='utf8mb4_unicode_ci', db_comment='md5 of file content')
    type = models.IntegerField(db_comment='css=1,js=2,ccss=3,ucss=4')
    mobile = models.IntegerField(db_comment='mobile=1')
    webp = models.IntegerField(db_comment='webp=1')
    expired = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_litespeed_url_file'


class WpNextend2ImageStorage(models.Model):
    hash = models.CharField(unique=True, max_length=32)
    image = models.TextField()
    value = models.TextField()

    class Meta:
        managed = False
        db_table = 'wp_nextend2_image_storage'


class WpNextend2SectionStorage(models.Model):
    application = models.CharField(max_length=20)
    section = models.CharField(max_length=128)
    referencekey = models.CharField(max_length=128)
    value = models.TextField()
    issystem = models.IntegerField(db_column='isSystem')  # Field name made lowercase.
    editable = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_nextend2_section_storage'


class WpNextend2Smartslider3Generators(models.Model):
    group = models.CharField(max_length=254)
    type = models.CharField(max_length=254)
    params = models.TextField()

    class Meta:
        managed = False
        db_table = 'wp_nextend2_smartslider3_generators'


class WpNextend2Smartslider3Sliders(models.Model):
    alias = models.TextField(blank=True, null=True)
    title = models.TextField()
    type = models.CharField(max_length=30)
    params = models.TextField()
    slider_status = models.CharField(max_length=50)
    time = models.DateTimeField()
    thumbnail = models.TextField()
    ordering = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_nextend2_smartslider3_sliders'


class WpNextend2Smartslider3SlidersXref(models.Model):
    pk = models.CompositePrimaryKey('group_id', 'slider_id')
    group_id = models.IntegerField()
    slider_id = models.IntegerField()
    ordering = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_nextend2_smartslider3_sliders_xref'


class WpNextend2Smartslider3Slides(models.Model):
    title = models.TextField(blank=True, null=True)
    slider = models.IntegerField()
    publish_up = models.DateTimeField()
    publish_down = models.DateTimeField()
    published = models.IntegerField()
    first = models.IntegerField()
    slide = models.TextField(blank=True, null=True)
    description = models.TextField()
    thumbnail = models.TextField(blank=True, null=True)
    params = models.TextField()
    ordering = models.IntegerField()
    generator_id = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_nextend2_smartslider3_slides'


class WpOptions(models.Model):
    option_id = models.BigAutoField(primary_key=True)
    option_name = models.CharField(unique=True, max_length=191)
    option_value = models.TextField()
    autoload = models.CharField(max_length=20)

    class Meta:
        managed = False
        db_table = 'wp_options'


class WpPostmeta(models.Model):
    meta_id = models.BigAutoField(primary_key=True)
    post_id = models.PositiveBigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_postmeta'


class WpPosts(models.Model):
    id = models.BigAutoField(db_column='ID', primary_key=True)  # Field name made lowercase.
    post_author = models.PositiveBigIntegerField()
    post_date = models.DateTimeField()
    post_date_gmt = models.DateTimeField()
    post_content = models.TextField()
    post_title = models.TextField()
    post_excerpt = models.TextField()
    post_status = models.CharField(max_length=20)
    comment_status = models.CharField(max_length=20)
    ping_status = models.CharField(max_length=20)
    post_password = models.CharField(max_length=255)
    post_name = models.CharField(max_length=200)
    to_ping = models.TextField()
    pinged = models.TextField()
    post_modified = models.DateTimeField()
    post_modified_gmt = models.DateTimeField()
    post_content_filtered = models.TextField()
    post_parent = models.PositiveBigIntegerField()
    guid = models.CharField(max_length=255)
    menu_order = models.IntegerField()
    post_type = models.CharField(max_length=20)
    post_mime_type = models.CharField(max_length=100)
    comment_count = models.BigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_posts'


class WpRedirects404(models.Model):
    id = models.BigAutoField(primary_key=True)
    url = models.TextField()
    ip_address = models.CharField(max_length=45, blank=True, null=True)
    referrer = models.TextField(blank=True, null=True)
    count = models.IntegerField()
    last_redirected = models.DateTimeField()
    created_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_redirects_404'


class WpTermRelationships(models.Model):
    pk = models.CompositePrimaryKey('object_id', 'term_taxonomy_id')
    object_id = models.PositiveBigIntegerField()
    term_taxonomy_id = models.PositiveBigIntegerField()
    term_order = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_term_relationships'


class WpTermTaxonomy(models.Model):
    term_taxonomy_id = models.BigAutoField(primary_key=True)
    term_id = models.PositiveBigIntegerField()
    taxonomy = models.CharField(max_length=32)
    description = models.TextField()
    parent = models.PositiveBigIntegerField()
    count = models.BigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_term_taxonomy'
        unique_together = (('term_id', 'taxonomy'),)


class WpTermmeta(models.Model):
    meta_id = models.BigAutoField(primary_key=True)
    term_id = models.PositiveBigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_termmeta'


class WpTerms(models.Model):
    term_id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=200)
    slug = models.CharField(max_length=200)
    term_group = models.BigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_terms'


class WpUsermeta(models.Model):
    umeta_id = models.BigAutoField(primary_key=True)
    user_id = models.PositiveBigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_usermeta'


class WpUsers(models.Model):
    id = models.BigAutoField(db_column='ID', primary_key=True)  # Field name made lowercase.
    user_login = models.CharField(max_length=60)
    user_pass = models.CharField(max_length=255)
    user_nicename = models.CharField(max_length=50)
    user_email = models.CharField(max_length=100)
    user_url = models.CharField(max_length=100)
    user_registered = models.DateTimeField()
    user_activation_key = models.CharField(max_length=255)
    user_status = models.IntegerField()
    display_name = models.CharField(max_length=250)

    class Meta:
        managed = False
        db_table = 'wp_users'


class WpWcAdminNoteActions(models.Model):
    action_id = models.BigAutoField(primary_key=True)
    note_id = models.PositiveBigIntegerField()
    name = models.CharField(max_length=255)
    label = models.CharField(max_length=255)
    query = models.TextField()
    status = models.CharField(max_length=255)
    actioned_text = models.CharField(max_length=255)
    nonce_action = models.CharField(max_length=255, blank=True, null=True)
    nonce_name = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_admin_note_actions'


class WpWcAdminNotes(models.Model):
    note_id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=255)
    type = models.CharField(max_length=20)
    locale = models.CharField(max_length=20)
    title = models.TextField()
    content = models.TextField()
    content_data = models.TextField(blank=True, null=True)
    status = models.CharField(max_length=200)
    source = models.CharField(max_length=200)
    date_created = models.DateTimeField()
    date_reminder = models.DateTimeField(blank=True, null=True)
    is_snoozable = models.IntegerField()
    layout = models.CharField(max_length=20)
    image = models.CharField(max_length=200, blank=True, null=True)
    is_deleted = models.IntegerField()
    is_read = models.IntegerField()
    icon = models.CharField(max_length=200)

    class Meta:
        managed = False
        db_table = 'wp_wc_admin_notes'


class WpWcCategoryLookup(models.Model):
    pk = models.CompositePrimaryKey('category_tree_id', 'category_id')
    category_tree_id = models.PositiveBigIntegerField()
    category_id = models.PositiveBigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wc_category_lookup'


class WpWcCustomerLookup(models.Model):
    customer_id = models.BigAutoField(primary_key=True)
    user_id = models.PositiveBigIntegerField(unique=True, blank=True, null=True)
    username = models.CharField(max_length=60)
    first_name = models.CharField(max_length=255)
    last_name = models.CharField(max_length=255)
    email = models.CharField(max_length=100, blank=True, null=True)
    date_last_active = models.DateTimeField(blank=True, null=True)
    date_registered = models.DateTimeField(blank=True, null=True)
    country = models.CharField(max_length=2)
    postcode = models.CharField(max_length=20)
    city = models.CharField(max_length=100)
    state = models.CharField(max_length=100)
    billing_phone = models.CharField(max_length=100)
    shipping_phone = models.CharField(max_length=100)

    class Meta:
        managed = False
        db_table = 'wp_wc_customer_lookup'


class WpWcDownloadLog(models.Model):
    download_log_id = models.BigAutoField(primary_key=True)
    timestamp = models.DateTimeField()
    permission_id = models.PositiveBigIntegerField()
    user_id = models.PositiveBigIntegerField(blank=True, null=True)
    user_ip_address = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_download_log'


class WpWcOrderAddresses(models.Model):
    id = models.BigAutoField(primary_key=True)
    order_id = models.PositiveBigIntegerField()
    address_type = models.CharField(max_length=20, blank=True, null=True)
    first_name = models.TextField(blank=True, null=True)
    last_name = models.TextField(blank=True, null=True)
    company = models.TextField(blank=True, null=True)
    address_1 = models.TextField(blank=True, null=True)
    address_2 = models.TextField(blank=True, null=True)
    city = models.TextField(blank=True, null=True)
    state = models.TextField(blank=True, null=True)
    postcode = models.TextField(blank=True, null=True)
    country = models.TextField(blank=True, null=True)
    email = models.CharField(max_length=320, blank=True, null=True)
    phone = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_order_addresses'
        unique_together = (('address_type', 'order_id'),)


class WpWcOrderCouponLookup(models.Model):
    pk = models.CompositePrimaryKey('order_id', 'coupon_id')
    order_id = models.PositiveBigIntegerField()
    coupon_id = models.BigIntegerField()
    date_created = models.DateTimeField()
    discount_amount = models.FloatField()

    class Meta:
        managed = False
        db_table = 'wp_wc_order_coupon_lookup'


class WpWcOrderOperationalData(models.Model):
    id = models.BigAutoField(primary_key=True)
    order_id = models.PositiveBigIntegerField(unique=True, blank=True, null=True)
    created_via = models.CharField(max_length=100, blank=True, null=True)
    woocommerce_version = models.CharField(max_length=20, blank=True, null=True)
    prices_include_tax = models.IntegerField(blank=True, null=True)
    coupon_usages_are_counted = models.IntegerField(blank=True, null=True)
    download_permission_granted = models.IntegerField(blank=True, null=True)
    cart_hash = models.CharField(max_length=100, blank=True, null=True)
    new_order_email_sent = models.IntegerField(blank=True, null=True)
    order_key = models.CharField(max_length=100, blank=True, null=True)
    order_stock_reduced = models.IntegerField(blank=True, null=True)
    date_paid_gmt = models.DateTimeField(blank=True, null=True)
    date_completed_gmt = models.DateTimeField(blank=True, null=True)
    shipping_tax_amount = models.DecimalField(max_digits=26, decimal_places=8, blank=True, null=True)
    shipping_total_amount = models.DecimalField(max_digits=26, decimal_places=8, blank=True, null=True)
    discount_tax_amount = models.DecimalField(max_digits=26, decimal_places=8, blank=True, null=True)
    discount_total_amount = models.DecimalField(max_digits=26, decimal_places=8, blank=True, null=True)
    recorded_sales = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_order_operational_data'


class WpWcOrderProductLookup(models.Model):
    pk = models.CompositePrimaryKey('order_item_id', 'order_id')
    order_item_id = models.PositiveBigIntegerField()
    order_id = models.PositiveBigIntegerField()
    product_id = models.PositiveBigIntegerField()
    variation_id = models.PositiveBigIntegerField()
    customer_id = models.PositiveBigIntegerField(blank=True, null=True)
    date_created = models.DateTimeField()
    product_qty = models.IntegerField()
    product_net_revenue = models.FloatField()
    product_gross_revenue = models.FloatField()
    coupon_amount = models.FloatField()
    tax_amount = models.FloatField()
    shipping_amount = models.FloatField()
    shipping_tax_amount = models.FloatField()

    class Meta:
        managed = False
        db_table = 'wp_wc_order_product_lookup'


class WpWcOrderStats(models.Model):
    order_id = models.PositiveBigIntegerField(primary_key=True)
    parent_id = models.PositiveBigIntegerField()
    date_created = models.DateTimeField()
    date_created_gmt = models.DateTimeField()
    date_paid = models.DateTimeField(blank=True, null=True)
    date_completed = models.DateTimeField(blank=True, null=True)
    num_items_sold = models.IntegerField()
    total_sales = models.FloatField()
    tax_total = models.FloatField()
    shipping_total = models.FloatField()
    net_total = models.FloatField()
    returning_customer = models.IntegerField(blank=True, null=True)
    status = models.CharField(max_length=20)
    customer_id = models.PositiveBigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wc_order_stats'


class WpWcOrderTaxLookup(models.Model):
    pk = models.CompositePrimaryKey('order_id', 'tax_rate_id', 'order_item_id')
    order_id = models.PositiveBigIntegerField()
    tax_rate_id = models.PositiveBigIntegerField()
    order_item_id = models.PositiveBigIntegerField()
    date_created = models.DateTimeField()
    shipping_tax = models.FloatField()
    order_tax = models.FloatField()
    total_tax = models.FloatField()
    taxable_amount = models.FloatField()

    class Meta:
        managed = False
        db_table = 'wp_wc_order_tax_lookup'


class WpWcOrders(models.Model):
    id = models.PositiveBigIntegerField(primary_key=True)
    status = models.CharField(max_length=20, blank=True, null=True)
    currency = models.CharField(max_length=10, blank=True, null=True)
    type = models.CharField(max_length=20, blank=True, null=True)
    tax_amount = models.DecimalField(max_digits=26, decimal_places=8, blank=True, null=True)
    total_amount = models.DecimalField(max_digits=26, decimal_places=8, blank=True, null=True)
    customer_id = models.PositiveBigIntegerField(blank=True, null=True)
    billing_email = models.CharField(max_length=320, blank=True, null=True)
    date_created_gmt = models.DateTimeField(blank=True, null=True)
    date_updated_gmt = models.DateTimeField(blank=True, null=True)
    parent_order_id = models.PositiveBigIntegerField(blank=True, null=True)
    payment_method = models.CharField(max_length=100, blank=True, null=True)
    payment_method_title = models.TextField(blank=True, null=True)
    transaction_id = models.CharField(max_length=100, blank=True, null=True)
    ip_address = models.CharField(max_length=100, blank=True, null=True)
    user_agent = models.TextField(blank=True, null=True)
    customer_note = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_orders'


class WpWcOrdersMeta(models.Model):
    id = models.BigAutoField(primary_key=True)
    order_id = models.PositiveBigIntegerField(blank=True, null=True)
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_orders_meta'


class WpWcProductAttributesLookup(models.Model):
    pk = models.CompositePrimaryKey('product_or_parent_id', 'term_id', 'product_id', 'taxonomy')
    product_id = models.BigIntegerField()
    product_or_parent_id = models.BigIntegerField()
    taxonomy = models.CharField(max_length=32)
    term_id = models.BigIntegerField()
    is_variation_attribute = models.IntegerField()
    in_stock = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wc_product_attributes_lookup'


class WpWcProductDownloadDirectories(models.Model):
    url_id = models.BigAutoField(primary_key=True)
    url = models.CharField(max_length=256)
    enabled = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wc_product_download_directories'


class WpWcProductMetaLookup(models.Model):
    product_id = models.BigIntegerField(primary_key=True)
    sku = models.CharField(max_length=100, blank=True, null=True)
    virtual = models.IntegerField(blank=True, null=True)
    downloadable = models.IntegerField(blank=True, null=True)
    min_price = models.DecimalField(max_digits=19, decimal_places=4, blank=True, null=True)
    max_price = models.DecimalField(max_digits=19, decimal_places=4, blank=True, null=True)
    onsale = models.IntegerField(blank=True, null=True)
    stock_quantity = models.FloatField(blank=True, null=True)
    stock_status = models.CharField(max_length=100, blank=True, null=True)
    rating_count = models.BigIntegerField(blank=True, null=True)
    average_rating = models.DecimalField(max_digits=3, decimal_places=2, blank=True, null=True)
    total_sales = models.BigIntegerField(blank=True, null=True)
    tax_status = models.CharField(max_length=100, blank=True, null=True)
    tax_class = models.CharField(max_length=100, blank=True, null=True)
    global_unique_id = models.CharField(max_length=100, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_product_meta_lookup'


class WpWcRateLimits(models.Model):
    rate_limit_id = models.BigAutoField(primary_key=True)
    rate_limit_key = models.CharField(unique=True, max_length=200)
    rate_limit_expiry = models.PositiveBigIntegerField()
    rate_limit_remaining = models.SmallIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wc_rate_limits'


class WpWcReservedStock(models.Model):
    pk = models.CompositePrimaryKey('order_id', 'product_id')
    order_id = models.BigIntegerField()
    product_id = models.BigIntegerField()
    stock_quantity = models.FloatField()
    timestamp = models.DateTimeField()
    expires = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_wc_reserved_stock'


class WpWcStockNotificationmeta(models.Model):
    id = models.BigAutoField(primary_key=True)
    notification_id = models.PositiveBigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_stock_notificationmeta'


class WpWcStockNotifications(models.Model):
    id = models.BigAutoField(primary_key=True)
    product_id = models.PositiveBigIntegerField()
    user_id = models.PositiveBigIntegerField()
    user_email = models.CharField(max_length=100)
    status = models.CharField(max_length=20)
    date_created_gmt = models.DateTimeField(blank=True, null=True)
    date_modified_gmt = models.DateTimeField(blank=True, null=True)
    date_confirmed_gmt = models.DateTimeField(blank=True, null=True)
    date_last_attempt_gmt = models.DateTimeField(blank=True, null=True)
    date_notified_gmt = models.DateTimeField(blank=True, null=True)
    date_cancelled_gmt = models.DateTimeField(blank=True, null=True)
    cancellation_source = models.CharField(max_length=30, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wc_stock_notifications'


class WpWcTaxRateClasses(models.Model):
    tax_rate_class_id = models.BigAutoField(primary_key=True)
    name = models.CharField(max_length=200)
    slug = models.CharField(unique=True, max_length=200)

    class Meta:
        managed = False
        db_table = 'wp_wc_tax_rate_classes'


class WpWcWebhooks(models.Model):
    webhook_id = models.BigAutoField(primary_key=True)
    status = models.CharField(max_length=200)
    name = models.TextField()
    user_id = models.PositiveBigIntegerField()
    delivery_url = models.TextField()
    secret = models.TextField()
    topic = models.CharField(max_length=200)
    date_created = models.DateTimeField()
    date_created_gmt = models.DateTimeField()
    date_modified = models.DateTimeField()
    date_modified_gmt = models.DateTimeField()
    api_version = models.SmallIntegerField()
    failure_count = models.SmallIntegerField()
    pending_delivery = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wc_webhooks'


class WpWoocommerceApiKeys(models.Model):
    key_id = models.BigAutoField(primary_key=True)
    user_id = models.PositiveBigIntegerField()
    description = models.CharField(max_length=200, blank=True, null=True)
    permissions = models.CharField(max_length=10)
    consumer_key = models.CharField(max_length=64)
    consumer_secret = models.CharField(max_length=43)
    nonces = models.TextField(blank=True, null=True)
    truncated_key = models.CharField(max_length=7)
    last_access = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_api_keys'


class WpWoocommerceAttributeTaxonomies(models.Model):
    attribute_id = models.BigAutoField(primary_key=True)
    attribute_name = models.CharField(max_length=200)
    attribute_label = models.CharField(max_length=200, blank=True, null=True)
    attribute_type = models.CharField(max_length=20)
    attribute_orderby = models.CharField(max_length=20)
    attribute_public = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_attribute_taxonomies'


class WpWoocommerceDownloadableProductPermissions(models.Model):
    permission_id = models.BigAutoField(primary_key=True)
    download_id = models.CharField(max_length=36)
    product_id = models.PositiveBigIntegerField()
    order_id = models.PositiveBigIntegerField()
    order_key = models.CharField(max_length=200)
    user_email = models.CharField(max_length=200)
    user_id = models.PositiveBigIntegerField(blank=True, null=True)
    downloads_remaining = models.CharField(max_length=9, blank=True, null=True)
    access_granted = models.DateTimeField()
    access_expires = models.DateTimeField(blank=True, null=True)
    download_count = models.PositiveBigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_downloadable_product_permissions'


class WpWoocommerceLog(models.Model):
    log_id = models.BigAutoField(primary_key=True)
    timestamp = models.DateTimeField()
    level = models.SmallIntegerField()
    source = models.CharField(max_length=200)
    message = models.TextField()
    context = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_log'


class WpWoocommerceOrderItemmeta(models.Model):
    meta_id = models.BigAutoField(primary_key=True)
    order_item_id = models.PositiveBigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_order_itemmeta'


class WpWoocommerceOrderItems(models.Model):
    order_item_id = models.BigAutoField(primary_key=True)
    order_item_name = models.TextField()
    order_item_type = models.CharField(max_length=200)
    order_id = models.PositiveBigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_order_items'


class WpWoocommercePaymentTokenmeta(models.Model):
    meta_id = models.BigAutoField(primary_key=True)
    payment_token_id = models.PositiveBigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_payment_tokenmeta'


class WpWoocommercePaymentTokens(models.Model):
    token_id = models.BigAutoField(primary_key=True)
    gateway_id = models.CharField(max_length=200)
    token = models.TextField()
    user_id = models.PositiveBigIntegerField()
    type = models.CharField(max_length=200)
    is_default = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_payment_tokens'


class WpWoocommerceSessions(models.Model):
    session_id = models.BigAutoField(primary_key=True)
    session_key = models.CharField(unique=True, max_length=32)
    session_value = models.TextField()
    session_expiry = models.PositiveBigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_sessions'


class WpWoocommerceShippingZoneLocations(models.Model):
    location_id = models.BigAutoField(primary_key=True)
    zone_id = models.PositiveBigIntegerField()
    location_code = models.CharField(max_length=200)
    location_type = models.CharField(max_length=40)

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_shipping_zone_locations'


class WpWoocommerceShippingZoneMethods(models.Model):
    zone_id = models.PositiveBigIntegerField()
    instance_id = models.BigAutoField(primary_key=True)
    method_id = models.CharField(max_length=200)
    method_order = models.PositiveBigIntegerField()
    is_enabled = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_shipping_zone_methods'


class WpWoocommerceShippingZones(models.Model):
    zone_id = models.BigAutoField(primary_key=True)
    zone_name = models.CharField(max_length=200)
    zone_order = models.PositiveBigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_shipping_zones'


class WpWoocommerceTaxRateLocations(models.Model):
    location_id = models.BigAutoField(primary_key=True)
    location_code = models.CharField(max_length=200)
    tax_rate_id = models.PositiveBigIntegerField()
    location_type = models.CharField(max_length=40)

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_tax_rate_locations'


class WpWoocommerceTaxRates(models.Model):
    tax_rate_id = models.BigAutoField(primary_key=True)
    tax_rate_country = models.CharField(max_length=2)
    tax_rate_state = models.CharField(max_length=200)
    tax_rate = models.CharField(max_length=8)
    tax_rate_name = models.CharField(max_length=200)
    tax_rate_priority = models.PositiveBigIntegerField()
    tax_rate_compound = models.IntegerField()
    tax_rate_shipping = models.IntegerField()
    tax_rate_order = models.PositiveBigIntegerField()
    tax_rate_class = models.CharField(max_length=200)

    class Meta:
        managed = False
        db_table = 'wp_woocommerce_tax_rates'


class WpWoofSd(models.Model):
    title = models.TextField(blank=True, null=True)
    type = models.CharField(max_length=32)
    template = models.IntegerField(blank=True, null=True)
    demo_taxonomy = models.CharField(max_length=96, blank=True, null=True)
    options = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_woof_sd'


class WpWoolentorAbandonedCart(models.Model):
    id = models.BigAutoField(primary_key=True)
    user_id = models.PositiveBigIntegerField(blank=True, null=True)
    user_email = models.CharField(max_length=100, blank=True, null=True)
    session_id = models.CharField(max_length=100, blank=True, null=True)
    cart_contents = models.TextField()
    cart_total = models.DecimalField(max_digits=10, decimal_places=2)
    cart_currency = models.CharField(max_length=10)
    customer_other_info = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    modified_at = models.DateTimeField()
    abandoned_at = models.DateTimeField(blank=True, null=True)
    recovered_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20)
    recovery_key = models.CharField(max_length=32, blank=True, null=True)
    unsubscribed = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_woolentor_abandoned_cart'


class WpWoolentorAbandonedCartEmailLogs(models.Model):
    id = models.BigAutoField(primary_key=True)
    cart_id = models.PositiveBigIntegerField()
    template_id = models.PositiveBigIntegerField(blank=True, null=True)
    subject = models.CharField(max_length=255)
    scheduled_at = models.DateTimeField(blank=True, null=True)
    sent_at = models.DateTimeField(blank=True, null=True)
    status = models.CharField(max_length=20, blank=True, null=True)
    email_data = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_woolentor_abandoned_cart_email_logs'


class WpWoolentorAbandonedCartEmailTemplates(models.Model):
    id = models.BigAutoField(primary_key=True)
    name = models.TextField()
    subject = models.TextField()
    body = models.TextField()
    status = models.CharField(max_length=20, blank=True, null=True)
    coupon_data = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField()
    modified_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_woolentor_abandoned_cart_email_templates'


class WpWpfFilters(models.Model):
    title = models.CharField(max_length=128, blank=True, null=True)
    setting_data = models.TextField(blank=True, null=True)
    meta_keys = models.CharField(max_length=255, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wpf_filters'


class WpWpfMetaKeys(models.Model):
    meta_mode = models.SmallIntegerField()
    meta_key = models.CharField(unique=True, max_length=255)
    taxonomy = models.CharField(max_length=255)
    meta_like = models.SmallIntegerField()
    parent = models.IntegerField()
    meta_type = models.SmallIntegerField()
    status = models.SmallIntegerField()
    added = models.DateTimeField()
    updated = models.DateTimeField(blank=True, null=True)
    locked = models.DateTimeField(blank=True, null=True)
    calculated = models.DateTimeField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wpf_meta_keys'


class WpWpfMetaValues(models.Model):
    id = models.BigAutoField(primary_key=True)
    key_id = models.IntegerField()
    key2 = models.CharField(max_length=32, db_collation='utf8mb3_bin')
    key3 = models.CharField(max_length=32, db_collation='utf8mb3_bin')
    key4 = models.CharField(max_length=32, db_collation='utf8mb3_bin')
    value = models.CharField(max_length=150, db_collation='utf8mb3_bin', blank=True, null=True)
    product_cnt = models.IntegerField()
    variation_cnt = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wpf_meta_values'
        unique_together = (('key_id', 'key2', 'key3', 'key4', 'value'),)


class WpWpfMetaValuesBk(models.Model):
    id = models.BigIntegerField(primary_key=True)
    key_id = models.IntegerField()
    key2 = models.CharField(max_length=32)
    key3 = models.CharField(max_length=32)
    key4 = models.CharField(max_length=32)
    value = models.CharField(max_length=150, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wpf_meta_values_bk'


class WpWpfmBackup(models.Model):
    backup_name = models.TextField(blank=True, null=True)
    backup_date = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wpfm_backup'


class WpWpformsAnalyticsForms(models.Model):
    pk = models.CompositePrimaryKey('form_id', 'period_date')
    form_id = models.PositiveBigIntegerField()
    period_date = models.DateField()
    views = models.PositiveIntegerField()
    unique_sessions = models.PositiveIntegerField()
    submissions = models.PositiveIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wpforms_analytics_forms'


class WpWpformsAnalyticsSnapshots(models.Model):
    id = models.BigAutoField(primary_key=True)
    form_id = models.PositiveBigIntegerField()
    session_id = models.CharField(max_length=64)
    trigger_type = models.PositiveIntegerField()
    page_number = models.PositiveIntegerField(blank=True, null=True)
    form_visible = models.PositiveIntegerField()
    payload = models.TextField()
    occurred_at = models.DateTimeField()
    processed = models.PositiveIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wpforms_analytics_snapshots'


class WpWpformsLogs(models.Model):
    id = models.BigAutoField(primary_key=True)
    title = models.CharField(max_length=255)
    message = models.TextField()
    types = models.CharField(max_length=255)
    create_at = models.DateTimeField()
    form_id = models.BigIntegerField(blank=True, null=True)
    entry_id = models.BigIntegerField(blank=True, null=True)
    user_id = models.BigIntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wpforms_logs'


class WpWpformsPaymentMeta(models.Model):
    id = models.BigAutoField(primary_key=True)
    payment_id = models.BigIntegerField()
    meta_key = models.CharField(max_length=255, blank=True, null=True)
    meta_value = models.TextField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_wpforms_payment_meta'


class WpWpformsPayments(models.Model):
    id = models.BigAutoField(primary_key=True)
    form_id = models.BigIntegerField()
    status = models.CharField(max_length=10)
    subtotal_amount = models.DecimalField(max_digits=26, decimal_places=8)
    discount_amount = models.DecimalField(max_digits=26, decimal_places=8)
    total_amount = models.DecimalField(max_digits=26, decimal_places=8)
    currency = models.CharField(max_length=3)
    entry_id = models.BigIntegerField()
    gateway = models.CharField(max_length=20)
    type = models.CharField(max_length=12)
    mode = models.CharField(max_length=4)
    transaction_id = models.CharField(max_length=40)
    customer_id = models.CharField(max_length=40)
    subscription_id = models.CharField(max_length=40)
    subscription_status = models.CharField(max_length=10)
    title = models.CharField(max_length=255)
    date_created_gmt = models.DateTimeField()
    date_updated_gmt = models.DateTimeField()
    is_published = models.IntegerField()

    class Meta:
        managed = False
        db_table = 'wp_wpforms_payments'


class WpWpformsProductEventsQueue(models.Model):
    id = models.BigAutoField(primary_key=True)
    event_name = models.CharField(max_length=64)
    event_context = models.CharField(max_length=20)
    properties = models.TextField(blank=True, null=True)
    occurred_at = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_wpforms_product_events_queue'


class WpWpformsTasksMeta(models.Model):
    id = models.BigAutoField(primary_key=True)
    action = models.CharField(max_length=255)
    data = models.TextField()
    date = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_wpforms_tasks_meta'


class WpYoastExpiringStore(models.Model):
    key_name = models.CharField(primary_key=True, max_length=255)
    value = models.TextField()
    exp = models.DateTimeField()

    class Meta:
        managed = False
        db_table = 'wp_yoast_expiring_store'


class WpYoastIndexable(models.Model):
    permalink = models.TextField(blank=True, null=True)
    permalink_hash = models.CharField(max_length=40, blank=True, null=True)
    object_id = models.BigIntegerField(blank=True, null=True)
    object_type = models.CharField(max_length=32)
    object_sub_type = models.CharField(max_length=32, blank=True, null=True)
    author_id = models.BigIntegerField(blank=True, null=True)
    post_parent = models.BigIntegerField(blank=True, null=True)
    title = models.TextField(blank=True, null=True)
    description = models.TextField(blank=True, null=True)
    breadcrumb_title = models.TextField(blank=True, null=True)
    post_status = models.CharField(max_length=20, blank=True, null=True)
    is_public = models.IntegerField(blank=True, null=True)
    is_protected = models.IntegerField(blank=True, null=True)
    has_public_posts = models.IntegerField(blank=True, null=True)
    number_of_pages = models.PositiveIntegerField(blank=True, null=True)
    canonical = models.TextField(blank=True, null=True)
    primary_focus_keyword = models.CharField(max_length=191, blank=True, null=True)
    primary_focus_keyword_score = models.IntegerField(blank=True, null=True)
    readability_score = models.IntegerField(blank=True, null=True)
    is_cornerstone = models.IntegerField(blank=True, null=True)
    is_robots_noindex = models.IntegerField(blank=True, null=True)
    is_robots_nofollow = models.IntegerField(blank=True, null=True)
    is_robots_noarchive = models.IntegerField(blank=True, null=True)
    is_robots_noimageindex = models.IntegerField(blank=True, null=True)
    is_robots_nosnippet = models.IntegerField(blank=True, null=True)
    twitter_title = models.TextField(blank=True, null=True)
    twitter_image = models.TextField(blank=True, null=True)
    twitter_description = models.TextField(blank=True, null=True)
    twitter_image_id = models.CharField(max_length=191, blank=True, null=True)
    twitter_image_source = models.TextField(blank=True, null=True)
    open_graph_title = models.TextField(blank=True, null=True)
    open_graph_description = models.TextField(blank=True, null=True)
    open_graph_image = models.TextField(blank=True, null=True)
    open_graph_image_id = models.CharField(max_length=191, blank=True, null=True)
    open_graph_image_source = models.TextField(blank=True, null=True)
    open_graph_image_meta = models.TextField(blank=True, null=True)
    link_count = models.IntegerField(blank=True, null=True)
    incoming_link_count = models.IntegerField(blank=True, null=True)
    prominent_words_version = models.PositiveIntegerField(blank=True, null=True)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField()
    blog_id = models.BigIntegerField()
    language = models.CharField(max_length=32, blank=True, null=True)
    region = models.CharField(max_length=32, blank=True, null=True)
    schema_page_type = models.CharField(max_length=64, blank=True, null=True)
    schema_article_type = models.CharField(max_length=64, blank=True, null=True)
    has_ancestors = models.IntegerField(blank=True, null=True)
    estimated_reading_time_minutes = models.IntegerField(blank=True, null=True)
    version = models.IntegerField(blank=True, null=True)
    object_last_modified = models.DateTimeField(blank=True, null=True)
    object_published_at = models.DateTimeField(blank=True, null=True)
    inclusive_language_score = models.IntegerField(blank=True, null=True)
    seo_title_score = models.IntegerField(blank=True, null=True)
    meta_description_score = models.IntegerField(blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_yoast_indexable'


class WpYoastIndexableHierarchy(models.Model):
    pk = models.CompositePrimaryKey('indexable_id', 'ancestor_id')
    indexable_id = models.PositiveIntegerField()
    ancestor_id = models.PositiveIntegerField()
    depth = models.PositiveIntegerField(blank=True, null=True)
    blog_id = models.BigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_yoast_indexable_hierarchy'


class WpYoastMigrations(models.Model):
    version = models.CharField(unique=True, max_length=191, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_yoast_migrations'


class WpYoastPrimaryTerm(models.Model):
    post_id = models.BigIntegerField(blank=True, null=True)
    term_id = models.BigIntegerField(blank=True, null=True)
    taxonomy = models.CharField(max_length=32)
    created_at = models.DateTimeField(blank=True, null=True)
    updated_at = models.DateTimeField()
    blog_id = models.BigIntegerField()

    class Meta:
        managed = False
        db_table = 'wp_yoast_primary_term'


class WpYoastSeoLinks(models.Model):
    id = models.BigAutoField(primary_key=True)
    url = models.CharField(max_length=255, blank=True, null=True)
    post_id = models.PositiveBigIntegerField(blank=True, null=True)
    target_post_id = models.PositiveBigIntegerField(blank=True, null=True)
    type = models.CharField(max_length=8, blank=True, null=True)
    indexable_id = models.PositiveIntegerField(blank=True, null=True)
    target_indexable_id = models.PositiveIntegerField(blank=True, null=True)
    height = models.PositiveIntegerField(blank=True, null=True)
    width = models.PositiveIntegerField(blank=True, null=True)
    size = models.PositiveIntegerField(blank=True, null=True)
    language = models.CharField(max_length=32, blank=True, null=True)
    region = models.CharField(max_length=32, blank=True, null=True)

    class Meta:
        managed = False
        db_table = 'wp_yoast_seo_links'



# ==============================================================================
# AI Marketing Manager Dashboard Models
# ==============================================================================

class Lead(models.Model):
    STAGE_CHOICES = [
        ('new', 'New'),
        ('in_progress', 'In Progress'),
        ('won', 'Won'),
        ('lost', 'Lost'),
    ]

    SOURCE_CHOICES = [
        ('website_form', 'Website Form'),
        ('google_ads', 'Google Ads'),
        ('meta_ads', 'Meta Ads'),
        ('live_chat', 'Live Chat'),
        ('whatsapp', 'WhatsApp'),
        ('instagram', 'Instagram'),
        ('facebook', 'Facebook'),
        # ('phone', 'Phone (AI Voice Agent)'),
        ('organic', 'Organic Search'),
    ]

    SCORE_CHOICES = [
        ('hot', 'Hot (70+)'),
        ('warm', 'Warm (45-69)'),
        ('cold', 'Cold (<45)'),
    ]

    name = models.CharField(max_length=255)
    source = models.CharField(max_length=50, choices=SOURCE_CHOICES, default='website_form')
    email = models.EmailField(blank=True, null=True)
    phone = models.CharField(max_length=50, blank=True, null=True)
    message = models.TextField(blank=True, null=True)
    score = models.IntegerField(default=50)
    score_category = models.CharField(max_length=20, choices=SCORE_CHOICES, default='warm')
    score_reasons = models.JSONField(default=list, blank=True)
    tags = models.JSONField(default=list, blank=True)
    stage = models.CharField(max_length=30, choices=STAGE_CHOICES, default='new')
    deal_value = models.DecimalField(max_digits=12, decimal_places=2, default=50000.00)
    is_hot_alert = models.BooleanField(default=False)
    is_called = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.name} ({self.source}) - {self.stage}"


class ActivityLog(models.Model):
    CATEGORY_CHOICES = [
        ('all', 'All'),
        ('lead', 'Leads'),
        ('follow', 'Follow-ups'),
        ('content', 'Content'),
        ('ads', 'Ads'),
        ('social', 'Social'),
        ('ai', 'AI Cycle'),
        ('you', 'You'),
    ]

    agent = models.CharField(max_length=50, default='orch')
    category = models.CharField(max_length=30, choices=CATEGORY_CHOICES, default='ai')
    what = models.TextField()
    why = models.TextField(blank=True, null=True)
    workflow_path = models.JSONField(default=list, blank=True)
    chips = models.JSONField(default=list, blank=True)
    created_at = models.DateTimeField(auto_now_add=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.category}] {self.agent}: {self.what[:50]}"


class Approval(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('auto_approved', 'Auto Approved'),
    ]

    item_type = models.CharField(max_length=50, default='Blog article')
    title = models.CharField(max_length=255)
    content_body = models.TextField(blank=True, null=True)
    agent = models.CharField(max_length=50, default='content')
    channel = models.CharField(max_length=50, default='Website')
    budget_amount = models.DecimalField(max_digits=10, decimal_places=2, default=0.00, blank=True, null=True)
    status = models.CharField(max_length=20, choices=STATUS_CHOICES, default='pending')
    scheduled_time = models.DateTimeField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    reviewed_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.item_type}: {self.title} ({self.status})"


class Escalation(models.Model):
    sender = models.CharField(max_length=150)
    channel = models.CharField(max_length=50, default='Instagram')
    message = models.TextField()
    reason = models.CharField(max_length=100, default='complaint')
    is_resolved = models.BooleanField(default=False)
    created_at = models.DateTimeField(auto_now_add=True)
    resolved_at = models.DateTimeField(blank=True, null=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.sender} on {self.channel} ({'Resolved' if self.is_resolved else 'Pending'})"


class MarketingGoalAndBudget(models.Model):
    month_year = models.CharField(max_length=20, default='2026-11')
    monthly_ad_budget = models.DecimalField(max_digits=12, decimal_places=2, default=45000.00)
    ad_spend_so_far = models.DecimalField(max_digits=12, decimal_places=2, default=0.00)
    daily_budget = models.DecimalField(max_digits=10, decimal_places=2, default=1500.00)
    target_leads = models.IntegerField(default=120)
    target_bookings = models.IntegerField(default=25)
    target_sessions = models.IntegerField(default=9000)
    target_published_content = models.IntegerField(default=30)
    latest_recommendation_title = models.CharField(max_length=255, blank=True, null=True)
    latest_recommendation_desc = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    def __str__(self):
        return f"Goals & Budget ({self.month_year})"


class HourlyAnalytic(models.Model):
    date = models.DateField()
    hour = models.PositiveSmallIntegerField()
    sessions = models.PositiveIntegerField(default=0)
    leads = models.PositiveIntegerField(default=0)

    class Meta:
        unique_together = ('date', 'hour')
        ordering = ['date', 'hour']

    def __str__(self):
        return f"{self.date} {self.hour:02d}:00 - Sessions: {self.sessions}, Leads: {self.leads}"


class AutomationRule(models.Model):
    rule_key = models.CharField(max_length=50, unique=True)
    when_trigger = models.TextField()
    then_action = models.TextField()
    done_by = models.CharField(max_length=100)
    user_control = models.CharField(max_length=150)
    fired_count = models.PositiveIntegerField(default=0)
    is_enabled = models.BooleanField(default=True)

    class Meta:
        ordering = ['id']

    def __str__(self):
        return f"{self.rule_key} (Fired: {self.fired_count})"


# ==============================================================================
# Multi-Agent Coordination Models (Agents 1, 2, 3, 4)
# ==============================================================================

class AgentTask(models.Model):
    STATUS_CHOICES = [
        ('pending', 'Pending'),
        ('running', 'Running'),
        ('completed', 'Completed'),
        ('failed', 'Failed'),
        ('waiting_for_approval', 'Waiting for Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
    ]

    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('critical', 'Critical'),
    ]

    agent_name = models.CharField(max_length=50, db_index=True)
    task_type = models.CharField(max_length=80, db_index=True)
    title = models.CharField(max_length=255)
    description = models.TextField(blank=True, default='')
    input_data = models.JSONField(default=dict, blank=True)
    output_data = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='pending', db_index=True)
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    requires_human = models.BooleanField(default=False)
    error_message = models.TextField(blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.agent_name}] {self.title} ({self.status})"


class AgentExecutionLog(models.Model):
    LEVEL_CHOICES = [
        ('INFO', 'Info'),
        ('WARNING', 'Warning'),
        ('ERROR', 'Error'),
        ('SUCCESS', 'Success'),
    ]

    task = models.ForeignKey(AgentTask, on_delete=models.SET_NULL, null=True, blank=True, related_name='execution_logs')
    agent_name = models.CharField(max_length=50, db_index=True)
    action = models.CharField(max_length=100)
    message = models.TextField()
    level = models.CharField(max_length=20, choices=LEVEL_CHOICES, default='INFO')
    details = models.JSONField(default=dict, blank=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.level}] {self.agent_name}: {self.action} ({self.created_at})"


class AgentContent(models.Model):
    STATUS_CHOICES = [
        ('draft_created', 'Draft Created (Agent 2)'),
        ('seo_reviewed', 'SEO Reviewed (Agent 3)'),
        ('waiting_approval', 'Waiting for Approval (Agent 1)'),
        ('approved', 'Approved by Business Owner'),
        ('rejected', 'Rejected by Business Owner'),
        ('wp_draft_created', 'WordPress Draft Created'),
    ]

    task = models.ForeignKey(AgentTask, on_delete=models.SET_NULL, null=True, blank=True, related_name='contents')
    topic = models.CharField(max_length=255)
    audience = models.CharField(max_length=255, blank=True, default='')
    content_brief = models.JSONField(default=dict, blank=True)
    blog_draft_title = models.CharField(max_length=255)
    blog_draft_excerpt = models.TextField(blank=True, default='')
    blog_draft_body = models.TextField()
    image_prompt = models.TextField(blank=True, default='')
    social_copy_seeds = models.JSONField(default=list, blank=True)
    seo_review = models.JSONField(default=dict, blank=True)
    revised_title = models.CharField(max_length=255, blank=True, default='')
    revised_body = models.TextField(blank=True, default='')
    advertising_proposal = models.JSONField(default=dict, blank=True)
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='draft_created', db_index=True)
    approval = models.ForeignKey(Approval, on_delete=models.SET_NULL, null=True, blank=True, related_name='agent_contents')
    wp_post_id = models.BigIntegerField(null=True, blank=True)
    wp_post_url = models.URLField(max_length=500, blank=True, null=True)
    wp_post_status = models.CharField(max_length=30, blank=True, default='')
    wp_featured_media_id = models.BigIntegerField(null=True, blank=True)
    wp_category_ids = models.JSONField(default=list, blank=True, null=True)
    wp_tag_ids = models.JSONField(default=list, blank=True, null=True)
    wp_last_synced_at = models.DateTimeField(null=True, blank=True)
    wp_error_details = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"{self.blog_draft_title} ({self.status})"


class SocialMediaDraft(models.Model):
    PLATFORM_CHOICES = [
        ('Facebook', 'Facebook'),
        ('Instagram', 'Instagram'),
        ('LinkedIn', 'LinkedIn'),
        ('YouTube', 'YouTube'),
        ('Twitter', 'Twitter / X'),
    ]

    STATUS_CHOICES = [
        ('draft', 'Draft (Agent 4)'),
        ('pending_approval', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('published', 'Published'),
    ]

    content = models.ForeignKey(AgentContent, on_delete=models.SET_NULL, null=True, blank=True, related_name='social_drafts')
    task = models.ForeignKey(AgentTask, on_delete=models.SET_NULL, null=True, blank=True, related_name='social_drafts')
    platform = models.CharField(max_length=30, choices=PLATFORM_CHOICES, db_index=True)
    post_text = models.TextField()
    hashtags = models.JSONField(default=list, blank=True)
    image_prompt = models.TextField(blank=True, default='')
    status = models.CharField(max_length=30, choices=STATUS_CHOICES, default='draft', db_index=True)
    approval = models.ForeignKey(Approval, on_delete=models.SET_NULL, null=True, blank=True, related_name='social_media_drafts')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[{self.platform}] {self.post_text[:40]}... ({self.status})"


class CustomerReplySuggestion(models.Model):
    STATUS_CHOICES = [
        ('not_sent_human_review_required', 'Not Sent (Human Review Required)'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('sent', 'Sent by Human'),
    ]

    PRIORITY_CHOICES = [
        ('low', 'Low'),
        ('medium', 'Medium'),
        ('high', 'High'),
        ('urgent', 'Urgent'),
    ]

    lead = models.ForeignKey(Lead, on_delete=models.SET_NULL, null=True, blank=True, related_name='reply_suggestions')
    task = models.ForeignKey(AgentTask, on_delete=models.SET_NULL, null=True, blank=True, related_name='reply_suggestions')
    customer_message = models.TextField()
    suggested_reply = models.TextField()
    intent = models.CharField(max_length=100, blank=True, default='')
    lead_priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium')
    needs_human_escalation = models.BooleanField(default=False)
    escalation_reason = models.CharField(max_length=255, blank=True, default='')
    send_status = models.CharField(max_length=40, choices=STATUS_CHOICES, default='not_sent_human_review_required', db_index=True)
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"Suggestion for {self.lead.name if self.lead else 'Customer'}: {self.intent} ({self.send_status})"


class SeoTaskRecord(models.Model):
    """
    Blueprint Section C Standard Task Record for 250-capability SEO audits,
    controlled implementations, before/after state tracking, post-change validation,
    and rollback support.
    """
    PRIORITY_CHOICES = [
        ('critical', 'Critical'),
        ('high', 'High'),
        ('medium', 'Medium'),
        ('low', 'Low'),
    ]

    APPROVAL_CHOICES = [
        ('not_required', 'Not Required'),
        ('pending', 'Pending Approval'),
        ('approved', 'Approved'),
        ('rejected', 'Rejected'),
        ('rolled_back', 'Rolled Back'),
    ]

    EXECUTION_CHOICES = [
        ('audited', 'Audited'),
        ('executed', 'Executed'),
        ('validated', 'Validated Live'),
        ('failed', 'Failed'),
        ('rolled_back', 'Rolled Back'),
        ('manual_required', 'Manual Action Required'),
    ]

    capability_id = models.PositiveIntegerField(db_index=True)
    capability_name = models.CharField(max_length=200)
    module_name = models.CharField(max_length=120, db_index=True)
    site_url = models.URLField(max_length=500)
    target_url = models.URLField(max_length=500, blank=True, default='')
    wp_post_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    page_type = models.CharField(max_length=40, blank=True, default='page')
    finding = models.TextField()
    evidence = models.JSONField(default=dict, blank=True)
    why_it_matters = models.TextField(blank=True, default='')
    priority = models.CharField(max_length=20, choices=PRIORITY_CHOICES, default='medium', db_index=True)
    proposed_action = models.TextField(blank=True, default='')
    approval_status = models.CharField(max_length=20, choices=APPROVAL_CHOICES, default='not_required', db_index=True)
    execution_status = models.CharField(max_length=30, choices=EXECUTION_CHOICES, default='audited', db_index=True)
    before_state = models.JSONField(default=dict, blank=True)
    after_state = models.JSONField(default=dict, blank=True)
    validation_result = models.JSONField(default=dict, blank=True)
    rollback_notes = models.TextField(blank=True, default='')
    created_at = models.DateTimeField(auto_now_add=True, db_index=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-created_at']

    def __str__(self):
        return f"[Cap #{self.capability_id}] {self.capability_name} ({self.execution_status})"


class PostPublishMonitorRecord(models.Model):
    """
    Tracks published WordPress posts eligible for post-publishing SEO monitoring
    (24h/48h Indexing, 7-Day Performance, and 30-Day SEO Report).
    Strictly tracks status='publish' posts only; test runs never alter production schedules.
    """
    wp_post_id = models.BigIntegerField(db_index=True)
    site_url = models.URLField(max_length=500)
    post_title = models.CharField(max_length=500)
    published_url = models.URLField(max_length=500, db_index=True)
    post_status = models.CharField(max_length=30, default='publish', db_index=True)
    published_at = models.DateTimeField(null=True, blank=True, db_index=True)

    # Current observed summary state (read-only)
    last_indexing_status = models.CharField(max_length=60, default='Indexing Unknown')
    last_24h_checked_at = models.DateTimeField(null=True, blank=True)
    last_48h_checked_at = models.DateTimeField(null=True, blank=True)
    last_7d_checked_at = models.DateTimeField(null=True, blank=True)
    last_30d_report_at = models.DateTimeField(null=True, blank=True)

    # Separate Production Schedule targets (anchored strictly to published_at)
    scheduled_24h_at = models.DateTimeField(null=True, blank=True)
    scheduled_48h_at = models.DateTimeField(null=True, blank=True)
    scheduled_7d_at = models.DateTimeField(null=True, blank=True)
    scheduled_30d_at = models.DateTimeField(null=True, blank=True)

    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-published_at', '-created_at']
        unique_together = [('site_url', 'wp_post_id')]

    def __str__(self):
        return f"WP #{self.wp_post_id} ({self.post_status}): {self.post_title[:50]}"


class SeoMonitoringRunRecord(models.Model):
    """
    Persists individual test/production execution checkpoints, performance pulls,
    API status/responses, and 30-day report snapshots with idempotency protection.
    """
    MONITORING_TYPES = [
        ('indexing_24h', '24-Hour Indexing Check'),
        ('indexing_48h', '48-Hour Indexing Check'),
        ('performance_7d', '7-Day Performance Check'),
        ('report_30d', '30-Day SEO Performance Report'),
    ]

    EXECUTION_MODES = [
        ('test', 'Test Mode (Immediate)'),
        ('production', 'Production Mode (Scheduled)'),
    ]

    monitor = models.ForeignKey(
        PostPublishMonitorRecord,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name='monitoring_runs'
    )
    wp_post_id = models.BigIntegerField(null=True, blank=True, db_index=True)
    site_url = models.URLField(max_length=500, default='')
    target_url = models.URLField(max_length=500, blank=True, default='')

    monitoring_type = models.CharField(max_length=30, choices=MONITORING_TYPES, db_index=True)
    checkpoint_label = models.CharField(max_length=120)
    execution_mode = models.CharField(max_length=20, choices=EXECUTION_MODES, default='test', db_index=True)
    simulated_checkpoint = models.BooleanField(default=True)

    actual_executed_at = models.DateTimeField(db_index=True)
    scheduled_for_at = models.DateTimeField(null=True, blank=True)
    date_range_start = models.DateField(null=True, blank=True)
    date_range_end = models.DateField(null=True, blank=True)

    indexing_status = models.CharField(max_length=60, blank=True, default='')
    api_provider = models.CharField(max_length=120, blank=True, default='')
    api_response_status = models.CharField(max_length=60, blank=True, default='')
    metrics_json = models.JSONField(default=dict, blank=True)
    report_payload = models.JSONField(default=dict, blank=True)
    error_details = models.TextField(blank=True, default='')
    report_status = models.CharField(max_length=40, default='completed', db_index=True)

    idempotency_key = models.CharField(max_length=180, unique=True, db_index=True)
    created_at = models.DateTimeField(auto_now_add=True)
    updated_at = models.DateTimeField(auto_now=True)

    class Meta:
        ordering = ['-actual_executed_at', '-created_at']

    def __str__(self):
        return f"[{self.execution_mode.upper()}] {self.checkpoint_label} · Post #{self.wp_post_id} ({self.report_status})"

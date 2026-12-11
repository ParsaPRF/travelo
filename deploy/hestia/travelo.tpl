#=========================================================================#
# travelo: Django behind gunicorn, no php                                 #
#=========================================================================#

server {
	listen      %ip%:%web_port%;
	server_name %domain_idn% %alias_idn%;
	access_log  /var/log/nginx/domains/%domain%.log combined;
	access_log  /var/log/nginx/domains/%domain%.bytes bytes;
	error_log   /var/log/nginx/domains/%domain%.error.log error;

	client_max_body_size 25M;

	include %home%/%user%/conf/web/%domain%/nginx.forcessl.conf*;

	# Not Django settings, so nginx adds them. The rest of the security headers
	# (HSTS, nosniff, referrer policy, frame options) come from the app itself.
	add_header Permissions-Policy "geolocation=(), microphone=(), camera=()" always;
	add_header X-Permitted-Cross-Domain-Policies "none" always;

	location ~ /\.(?!well-known\/) {
		deny all;
		return 404;
	}

	location /static/ {
		alias /home/parsa/travelo/static/;
		expires 30d;
		access_log off;
		add_header Cache-Control "public";
		add_header X-Content-Type-Options "nosniff" always;
	}

	location /media/ {
		alias /home/parsa/travelo/media/;
		expires 7d;
		access_log off;
		# a .svg or a .html in an upload is not something to render inline
		add_header X-Content-Type-Options "nosniff" always;
	}

	location / {
		# the zone and the map live in /etc/nginx/conf.d/travelo-security.conf,
		# this only counts POSTs and only per IP
		limit_req zone=travelo_post burst=10 nodelay;
		proxy_pass http://unix:/run/travelo/gunicorn.sock;
		proxy_set_header Host $host;
		proxy_set_header X-Real-IP $remote_addr;
		proxy_set_header X-Forwarded-For $proxy_add_x_forwarded_for;
		proxy_set_header X-Forwarded-Proto $scheme;
		proxy_redirect off;
	}

	location /error/ {
		alias %home%/%user%/web/%domain%/document_errors/;
	}

	include %home%/%user%/conf/web/%domain%/nginx.conf_*;
}

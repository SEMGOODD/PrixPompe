{{/*
Nom de base des ressources.
Si le nom de la release contient déjà le nom du chart (release "prixpompe"),
on ne le répète pas : "prixpompe-api" plutôt que "prixpompe-prixpompe-api".
*/}}


{{- define "prixpompe.fullname" -}}
{{- if contains .Chart.Name .Release.Name -}}
{{- .Release.Name | trunc 63 | trimSuffix "-" -}}
{{- else -}}
{{- printf "%s-%s" .Release.Name .Chart.Name | trunc 63 | trimSuffix "-" -}}
{{- end -}}
{{- end -}}


{{/*
Labels de SÉLECTION : minimaux et stables.
Utilisés dans spec.selector (immuable) et dans les selectors des Services.
*/}}
{{- define "prixpompe.selectorLabels" -}}
app.kubernetes.io/name: {{ .Chart.Name }}
app.kubernetes.io/instance: {{ .Release.Name }}
{{- end -}}


{{/*
Labels COMPLETS : ceux de sélection + des informations descriptives.
À mettre dans metadata.labels de toutes les ressources (jamais dans un selector).
*/}}
{{- define "prixpompe.labels" -}}
{{ include "prixpompe.selectorLabels" . }}
app.kubernetes.io/version: {{ .Chart.AppVersion | quote }}
app.kubernetes.io/managed-by: {{ .Release.Service }}
helm.sh/chart: {{ printf "%s-%s" .Chart.Name .Chart.Version | replace "+" "_" }}
{{- end -}}


{{/*
Adresse PostgreSQL "hôte:port" : le Service du sous-chart s'il est activé,
sinon une base externe (RDS, Cloud SQL...).
*/}}

{{- define "prixpompe.databaseAddress" -}}
{{- if .Values.postgresql.enabled -}}
{{- printf "%s-postgresql:%v" .Release.Name .Values.postgresql.service.port -}}
{{- else -}}
{{- printf "%s:%v" (required "externalDatabase.host est obligatoire si postgresql.enabled=false" .Values.externalDatabase.host) .Values.externalDatabase.port -}}
{{- end -}}
{{- end -}}


{{/*
Variables d'env de connexion à la base, partagées par api, worker et alerts.
Le mot de passe vient du Secret ; Kubernetes l'insère dans DATABASE_URL via $(DB_PASSWORD).
*/}}

{{- define "prixpompe.databaseEnv" -}}
- name: DB_PASSWORD
  valueFrom:
    secretKeyRef:
      name: {{ required "global.existingSecret est obligatoire" .Values.global.existingSecret }}
      key: {{ .Values.postgresql.auth.passwordKey }}
- name: DATABASE_URL
  value: "postgresql://{{ .Values.postgresql.auth.username }}:$(DB_PASSWORD)@{{ include "prixpompe.databaseAddress" . }}/{{ .Values.postgresql.auth.database }}"
{{- end -}}


{{/*
Hôte SMTP pour alerts : le Mailpit du chart s'il est activé, sinon alerts.smtp.host.
*/}}
{{- define "prixpompe.smtpHost" -}}
{{- if .Values.mailpit.enabled -}}
{{- printf "%s-mailpit" (include "prixpompe.fullname" .) -}}
{{- else -}}
{{- required "alerts.smtp.host est obligatoire si mailpit.enabled=false" .Values.alerts.smtp.host -}}
{{- end -}}
{{- end -}}
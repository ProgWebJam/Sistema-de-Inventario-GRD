import re
from django.shortcuts import render, redirect, get_object_or_404
from .models import Usuario, Ubicacion, Estado, Foto, Bien , AsignacionBienUsuario
from django.db import IntegrityError
from django.db.models.deletion import ProtectedError
from django.db.models import Count
from django.shortcuts import render
from django.contrib.auth import logout
from functools import wraps
from django.views.decorators.cache import never_cache
from django.contrib.auth.hashers import make_password, check_password

#ROLES DE USUARIO
def _obtener_rol_actual(request):
    return (request.session.get('rol') or '').strip()

def _es_admin(request):
    return _obtener_rol_actual(request) == 'Administrador'

def _es_invitado(request):
    return _obtener_rol_actual(request) == 'Invitado'

def _es_cuentante(request):
    return _obtener_rol_actual(request) == 'Cuentante'

# FUNCIO DE LOGEO.
def login_view(request):
    #Declarar variale
    error = None
    #Condicion si el metodo de envio de datos es iguala POST
    if request.method == 'POST':
        #Declara las variables e igualarlas a lo que trae en la base de datos
        nombre_ingreso = request.POST.get('nombre_usuario')
        password_ingreso = request.POST.get('password')

        try:
            usuario_db = Usuario.objects.get(nombre_usuario=nombre_ingreso)

            # 1. Verifica contra contraseña hasheada
            password_valida = check_password(password_ingreso, usuario_db.password)

            # 2. Compatibilidad temporal para usuarios antiguos en texto plano:
            # si coincide en texto plano, se migra automáticamente a hash al entrar
            if not password_valida and usuario_db.password == password_ingreso:
                usuario_db.password = make_password(password_ingreso)
                usuario_db.save(update_fields=['password'])
                password_valida = True

            if password_valida:
            # 1. Guardamos el usuario y rol real en la sesión de Django
                request.session['usuario_id'] = usuario_db.pk
                request.session['nombre_usuario'] = usuario_db.nombre_usuario
                request.session['rol'] = usuario_db.rol
                return redirect('pagina_inicio')
            else:
                error = "Contraseña Incorrecta."
        except Usuario.DoesNotExist:
            error = "El usuario no esta registrado en el sistema."        

    return render(request, 'gestion/login.html',{'error': error})

def cerrar_sesion(request):
    # Cierra sesión si usas auth de Django
    logout(request)
    # Elimina todas las variables y el ID de sesión en el servidor
    request.session.flush()
    # Cambia 'login' por el name de tu ruta de inicio de sesión
    return redirect('login')

def sesion_requerida(view_func):
    @wraps(view_func)
    def wrapper(request, *args, **kwargs):
        # Si usas auth de Django: if not request.user.is_authenticated:
        if not request.session.get('usuario_id'):
            return redirect('login')
        return view_func(request, *args, **kwargs)
    return wrapper    

#FUNCION CREAR USUARIO
""" def crear_usuario(request):
    error = None
    success = None
    if request.method == 'POST':
        nombre = request.POST.get('nombre_usuario')
        password = request.POST.get('password')
        rol = request.POST.get('rol')

        #-----VALIDAR SEGURIDAD CONTRASEÑA-----#
        #Validar que la contraseña sea igual o mayor a 8 caracteres
        if len(password) < 8:
            error = "La contraseña debe tener al menos 8 caracteres."
        #Validar que la contraseña tenga al menos una mayuscula
        elif not re.search(r'[A-Z]',password):
            error = "La contraseña debe contener al menos una letra mayúscula."
        #Validar que la contraseña tenga al menos una minuscula
        elif not re.search(r'[a-z]',password):
            error = "La contraseña debe contener al menos una letra minúscula."
        #Validar que la contraseña tenga caracter especial    
        elif not re.search(r'[!@#$%^&*(),.?":{}|<>\-_=+]',password):
            error = "La contraseña debe contener al menos un carácter especial (ej. @, #, $, etc.)."
        else:
            try:
                #Validar que no alla usuario duplicado
                if Usuario.objects.filter(nombre_usuario=nombre).exists():
                    error = "El nombre de usuario ya se encuentra resgistrado."
                else:
                    Usuario.objects.create(
                        nombre_usuario=nombre,
                        password=password,
                        rol=rol
                    )
                    success = "¡Usuario creado con Exito! Ya puede iniciar sesion."
            except Exception as e:
                #error = "Error: El nombre de usuario ya existe o los datos son invalido. "
                error = f"Error técnico de BD: {e}" 
    
    return render(request, 'gestion/crear_usuario.html',{'error':error, 'sucess':success})      """       
#####################################USUARIO#################################
# 1. FUNCIÓN AUXILIAR (Helper para procesar el registro)
# Función interna reutilizable para validar y crear usuarios
def _validar_password_usuario(password):

        #-----VALIDAR SEGURIDAD CONTRASEÑA-----#
        #Validar que la contraseña sea igual o mayor a 8 caracteres
        if len(password) < 8:
            return "La contraseña debe tener al menos 8 caracteres."
        #Validar que la contraseña tenga al menos una mayuscula
        elif not re.search(r'[A-Z]',password):
            return "La contraseña debe contener al menos una letra mayúscula."
        #Validar que la contraseña tenga al menos una minuscula
        elif not re.search(r'[a-z]',password):
            return "La contraseña debe contener al menos una letra minúscula."
        #Validar que la contraseña tenga caracter especial    
        elif not re.search(r'[!@#$%^&*(),.?":{}|<>\-_=+]',password):
            return "La contraseña debe contener al menos un carácter especial (ej. @, #, $, etc.)."
               
        return None  

# 2. VISTA 1: El registro público (Desde el Login, diseño centrado)
""" def crear_usuario_publico(request):
    error, success = _procesar_creacion_usuario(request)
    context = {'error': error, 'success': success}
    return render(request, 'gestion/crear_usuario.html', context) """

@never_cache
@sesion_requerida
# 3. VISTA 2: La gestión interna (Dentro del Dashboard, con tabla y sidebar)
def gestionar_usuario(request):
    # Reutilizamos la misma lógica de creación si envían el formulario
    #error, success = _procesar_creacion_usuario(request)

    error = None
    success = None
    usuario_editar = None
    error_restriccion = None

    editar_id = request.GET.get('editar')

    if (_es_invitado(request) or _es_cuentante(request)) and (request.method == 'POST' or request.GET.get('editar')): #ROL USUARIO INVITADO / CUENTANTE
    #if _es_invitado(request) and (request.method == 'POST' or editar_id):#ROL CUENTANTE CRUD / INVITADO LISTAR
        error = "Tu rol de Invitado solo permite consultar y listar registro." #ROL USUARIO INVITADO / CUENTANTE

    else:

        if editar_id:
            usuario_editar = get_object_or_404(Usuario, pk=editar_id)

        if request.method == 'POST':
            eliminar_id = (request.POST.get('eliminar_id') or '').strip()

            # MODO ELIMINAR
            if eliminar_id:
                try:
                    usuario_eliminar = get_object_or_404(Usuario, pk=eliminar_id)

                    #RESTRICCION ELIMINAR USUARIO ACTUAL#
                    sesion_id = (
                        request.session.get('id_usuario')
                        or request.session.get('usuario_id')
                    )
                    sesion_nombre = request.session.get('nombre_usuario')

                    el_mismo_usuario = (
                        (sesion_id is not None and str(usuario_eliminar.pk) == str(sesion_id))
                        or (sesion_nombre and usuario_eliminar.nombre_usuario == sesion_nombre)
                    )

                    if el_mismo_usuario:
                        error_restriccion = ("No se puede eliminar el usuario que tiene la sesion activa.")
                    else:
                        usuario_eliminar.delete()
                        success = "¡Usuario eliminado con éxito!"

                        if usuario_editar and str(usuario_editar.pk) == str(eliminar_id):
                            usuario_editar = None

                except (ProtectedError, IntegrityError):
                    error_restriccion = ("No se puede eliminar este Usuario porque tiene registros asociados en la base de datos.")
                except Exception as e:
                    error = f"Error técnico al eliminar el bien: {e}"

            # MODO EDITAR Y MODO CREAR        
            else:
                nombre = (request.POST.get('nombre_usuario') or '').strip()
                password = request.POST.get('password') or ''
                rol = request.POST.get('rol')
                id_registro = request.POST.get('id_usuario')

                try:
                    #MODO EDITAR
                    if id_registro:
                        usuario_obj = get_object_or_404(Usuario, pk=id_registro)

                        if Usuario.objects.filter(nombre_usuario=nombre).exclude(pk=usuario_obj.pk).exists():
                            error = "El nombre de usuario ya se encuentra registrado."
                        elif password:
                            error_pwd = _validar_password_usuario(password)
                            if error_pwd:
                                error = error_pwd
                            else:
                                usuario_obj.nombre_usuario = nombre
                                usuario_obj.rol = rol
                                #CONTRASEÑA HASH
                                usuario_obj.password = make_password(password)
                                usuario_obj.save()
                                success = "¡Usuario actualizado con éxito!"
                                usuario_editar = None
                        else:
                            # Si no se escribe nueva contraseña al editar, se mantiene la actual
                            usuario_obj.nombre_usuario = nombre
                            usuario_obj.rol = rol
                            usuario_obj.save()
                            success = "¡Usuario actualizado con éxito!"
                            usuario_editar = None

                    #MODO CREAR
                    else:
                        if Usuario.objects.filter(nombre_usuario=nombre).exists():
                            error = "El nombre de usuario ya se encuentra registrado."
                        else:
                            error_pwd = _validar_password_usuario(password)
                            if error_pwd:
                                error = error_pwd
                            else:
                                Usuario.objects.create(
                                    nombre_usuario=nombre,
                                    password=make_password(password),
                                    rol=rol
                                )
                                success = "¡Usuario creado con éxito!"

                except Exception as e:
                    #error = "Error: El nombre de usuario ya existe o los datos son invalido. "
                    error = f"Error técnico de BD: {e}" 

    # Consultamos todos los usuarios para la tabla resumen
    usuarios = Usuario.objects.all()

    context = {
        'usuarios': usuarios,
        'usuario_editar': usuario_editar,
        'error': error,
        'success': success,
        'nombre_usuario': request.session.get('nombre_usuario', 'Usuario'),
        'rol_usuario': request.session.get('rol','Invitado'),
        'error_restriccion': error_restriccion,
        'es_admin': _es_admin(request), #ROLES USUARIOS 
        'es_invitado': _es_invitado(request), #ROLES USUARIOS
        'es_cuentante': _es_cuentante(request), #ROLES USUARIOS
        'puede_gestionar_usuario': _es_admin(request), #ROLES USUARIOS
        #'puede_gestionar_usuario': _es_admin(request) or _es_cuentante(request),
    }
    return render(request,'gestion/usuario.html', context)

@never_cache
@sesion_requerida
#FUNCION PAGINA DE INICIO
def pagina_inicio(request):
    # 2. Recuperamos los datos de la sesión (si no hay sesión, muestra valores por defecto)
    nombre_usuario = request.session.get('nombre_usuario','Usuario')
    rol_usuario = request.session.get('rol','Invitado')

    # Conteos totales reales de cada tabla
    total_bienes = Bien.objects.count()
    total_usuarios = Usuario.objects.count()
    total_ubicaciones = Ubicacion.objects.count()
    total_estados = Estado.objects.count()
    total_fotos = Foto.objects.count()

    # Estadísticas agrupadas (ej. cuántos bienes hay por cada estado y por cada ubicación)
    bienes_por_estado = (
        Estado.objects.annotate(cantidad=Count('bien')).order_by('-cantidad')
    )

    bienes_por_ubicacion = (
        Ubicacion.objects.annotate(cantidad=Count('bien')).order_by('-cantidad')
    )

    context = {
        'nombre_usuario' : nombre_usuario,
        'rol_usuario' : rol_usuario,
        'total_bienes': total_bienes,
        'total_usuarios': total_usuarios,
        'total_ubicaciones': total_ubicaciones,
        'total_estados': total_estados,
        'total_fotos': total_fotos,
        'bienes_por_estado': bienes_por_estado,
        'bienes_por_ubicacion': bienes_por_ubicacion,
    }
    return render(request,'gestion/pagina_inicio.html',context)

@never_cache
@sesion_requerida
#FUNCION UBICACION
def gestionar_ubicacion(request):
    error = None
    success = None
    # Variable clave para saber si estamos editando
    ubicacion_editar = None
    error_restriccion = None
    

    # 1. Si la URL trae un 'editar_id', cargamos el objeto específico
    editar_id = request.GET.get('editar')

    if (_es_invitado(request) or _es_cuentante(request)) and (request.method == 'POST' or request.GET.get('editar')): #ROL USUARIO INVITADO / CUENTANTE
    #if _es_invitado(request) and (request.method == 'POST' or editar_id):#ROL CUENTANTE CRUD / INVITADO LISTAR
        error = "Tu rol de Invitado solo permite consultar y listar registro." #ROL USUARIO INVITADO / CUENTANTE

    else:

        if editar_id:
            ubicacion_editar = get_object_or_404(Ubicacion, pk=editar_id)

        if request.method == 'POST':
            eliminar_id = (request.POST.get('eliminar_id')or '').strip()

            #MODO ELIMINAR
            if eliminar_id:
                try:
                    ubicacion_eliminar = get_object_or_404(Ubicacion, pk=eliminar_id)
                    ubicacion_eliminar.delete()
                    success = "¡Ubicacion eliminado con éxito!"
                    if ubicacion_editar and str(ubicacion_editar.pk) == str(eliminar_id):
                        ubicacion_editar = None
                except (ProtectedError, IntegrityError):
                    error_restriccion = ("No se puede eliminar este bien porque tiene registro asociado en la base de datos.")
                except Exception as e:
                    error = f"Error técnico al eliminar el bien: {e}"      
            else:
                nombre_ubi = request.POST.get('nombre_ubicacion')
                # Campo oculto en el formulario
                id_registro = request.POST.get('id_ubicacion')

                # SI TIENE ID, ESTAMOS ACTUALIZANDO (EDITAR)
                try:
                    if id_registro:
                        ubicacion_obj = get_object_or_404(Ubicacion, pk=id_registro)
                        ubicacion_obj.nombre_ubicacion = nombre_ubi
                        ubicacion_obj.save()
                        success = "!Ubicación actualizada con éxito!"
                    else:    
                        if Ubicacion.objects.filter(nombre_ubicacion=nombre_ubi).exists():
                            error = "Esta ubicacion ya se encuentra registrado."
                        else:
                            Ubicacion.objects.create(nombre_ubicacion=nombre_ubi)
                            success = "¡Ubicacion registrada con éxito¡"

                    # Limpiamos la variable de edición tras guardar para que el formulario vuelva a modo "Crear"
                    ubicacion_editar = None

                except Exception as e:
                    error = f"Error técnico: {e}"

    # Obtenemos todas las ubicaciones para mostrarlas en una tabla resumen
    ubicaciones = Ubicacion.objects.all()

    context = {
        'ubicaciones': ubicaciones,
        # Se envía a la plantilla
        'ubicacion_editar': ubicacion_editar,
        'error': error,
        'success': success,
        'nombre_usuario': request.session.get('nombre_usuario', 'Usuario'),
        'rol_usuario': request.session.get('rol', 'Invitado'),
        'error_restriccion': error_restriccion,
        'rol_usuario': request.session.get('rol','Invitado'),
        'error_restriccion': error_restriccion,
        'es_admin': _es_admin(request), #ROLES USUARIOS 
        'es_invitado': _es_invitado(request), #ROLES USUARIOS
        'es_cuentante': _es_cuentante(request), #ROLES USUARIOS
        'puede_gestionar_usuario': _es_admin(request), #ROLES USUARIOS
        #'puede_gestionar_usuario': _es_admin(request) or _es_cuentante(request),
    }
    return render(request,'gestion/ubicacion.html', context)

@never_cache
@sesion_requerida
#FUNCION ESTADO
def gestionar_estado(request):
    error = None
    success = None
    estado_editar = None # Variable clave para saber si estamos editando
    #Error Restriccin estado usado
    error_restriccion = None

    edit_id = request.GET.get('editar')

    if (_es_invitado(request) or _es_cuentante(request)) and (request.method == 'POST' or request.GET.get('editar')): #ROL USUARIO INVITADO / CUENTANTE
    #if _es_invitado(request) and (request.method == 'POST' or editar_id):#ROL CUENTANTE CRUD / INVITADO LISTAR
        error = "Tu rol de Invitado solo permite consultar y listar registro." #ROL USUARIO INVITADO / CUENTANTE

    else:

        if edit_id:
            estado_editar = get_object_or_404(Estado, pk=edit_id)

        if request.method == 'POST':
            eliminar_id = (request.POST.get('eliminar_id') or '').strip()

            if eliminar_id:
                try:
                    estado_eliminar = get_object_or_404(Estado, pk=eliminar_id)
                
                    estado_eliminar.delete()

                    success = "¡Estado eliminado con éxito!"

                    if estado_editar and str(estado_editar.pk) == str(eliminar_id):
                        estado_editar = None

                except (ProtectedError, IntegrityError):
                    error_restriccion = ("No se puede eliminar este  porque tiene registros asociado en la base de datos.")

                except Exception as e:
                    error = f"Error técnico al eliminar el estado: {e}" 

            else:
                nombre_est = (request.POST.get('nombre_estado') or '').strip()
                id_registro = (request.POST.get('id_estado') or '').strip()

                try:

                    if id_registro:
                        estado_obj = get_object_or_404(Estado, pk=id_registro)
                        estado_obj.nombre_estado = nombre_est
                        estado_obj.save()
                        success = "¡Ubicación actualizada con éxito!"
                    else: 
                        if Estado.objects.filter(nombre_estado=nombre_est).exists():
                            error = "Este estado ya se encuentra registrada."
                        else:
                            Estado.objects.create(nombre_estado=nombre_est)
                            success = "¡Estado registrado con éxito!"

                    estado_editar = None

                except Exception as e:
                    error = f"Error técnico: {e}"

    # Obtenemos todas las ubicaciones para mostrarlas en una tabla resumen
    estados = Estado.objects.all()

    context = {
        'estados': estados,
        'estado_editar': estado_editar,
        'error': error,
        'success': success,
        'nombre_usaurio': request.session.get('nombre_usuario', 'Usuario'),
        'rol_usuario': request.session.get('rol','Invitado'),
        'error_restriccion': error_restriccion,
        'es_admin': _es_admin(request), #ROLES USUARIOS 
        'es_invitado': _es_invitado(request), #ROLES USUARIOS
        'es_cuentante': _es_cuentante(request), #ROLES USUARIOS
        'puede_gestionar_usuario': _es_admin(request), #ROLES USUARIOS
        #'puede_gestionar_usuario': _es_admin(request) or _es_cuentante(request),
    }
    return render(request, 'gestion/estado.html', context)

@never_cache
@sesion_requerida
#FUNCION FOTO
def gestionar_foto(request):
    error = None
    success = None
    # Variable clave para saber si estamos editando
    foto_editar = None
    error_restriccion = None

    # 1. Si la URL trae un 'editar_id', cargamos el objeto específico
    editar_id = request.GET.get('editar')

    if (_es_invitado(request) or _es_cuentante(request)) and (request.method == 'POST' or request.GET.get('editar')): #ROL USUARIO INVITADO / CUENTANTE
    #if _es_invitado(request) and (request.method == 'POST' or editar_id):#ROL CUENTANTE CRUD / INVITADO LISTAR
        error = "Tu rol de Invitado solo permite consultar y listar registro." #ROL USUARIO INVITADO / CUENTANTE
    
    else:

        if editar_id:
            foto_editar = get_object_or_404(Foto, pk=editar_id)

        if request.method == 'POST':
            eliminar_id = (request.POST.get('eliminar_id') or '').strip()

            if eliminar_id:
                try:
                    foto_eliminar = get_object_or_404(Foto, pk=eliminar_id)
                    archivo_a_borrar = foto_eliminar.archivo

                    foto_eliminar.delete()

                    # Elimina el archivo físico en media/fotos_bienes/ si existe
                    if foto_eliminar.archivo:
                        foto_eliminar.archivo.delete(save=False)


                    success = "¡Foto eliminado con éxito!"

                    if foto_editar and str(foto_editar) == str(eliminar_id):
                        foto_editar = None

                except (ProtectedError, IntegrityError):
                    error_restriccion = ("No se puede eliminar este estado porque tiene registros asociados en la base de datos.")
                except Exception as e:
                    error = f"Error técnico al eliminar el bien: {e}"

            else:
                nombre_img = request.POST.get('nombre_foto')
                # Capturamos el archivo adjunto desde el formulario
                archivo_imagen = request.FILES.get('archivo_imagen')
                id_registro = request.POST.get('id_foto')    

                try:
                    if id_registro:
                        foto_obj = get_object_or_404(Foto, pk=id_registro)
                        foto_obj.nombre_foto = nombre_img
                        if archivo_imagen:
                            foto_obj.archivo = archivo_imagen
                        foto_obj.save()
                        success = "! Foto actualizada con éxito¡"
                    else:
                        if Foto.objects.filter(nombre_foto=nombre_img).exists():
                            error = "Esta Foto ya se encientra registrada."
                        else:
                            Foto.objects.create(nombre_foto=nombre_img, archivo=archivo_imagen)
                            success = "¡Foto registrada con éxito!"

                    foto_editar = None

                except Exception as e:
                    error = f"Error técnico: {e}"

    # Obtenemos todas las Fotos para mostrarlas en una tabla resumen
    fotos = Foto.objects.all()

    context = {
        'fotos': fotos,
        'foto_editar': foto_editar,
        'error': error,
        'success': success,
        'nombre_usuario': request.session.get('nombre_usuario','Usuario'),
        'rol_usuario': request.session.get('rol','Invitado'),
        'error_restriccion': error_restriccion,
        'es_admin': _es_admin(request), #ROLES USUARIOS 
        'es_invitado': _es_invitado(request), #ROLES USUARIOS
        'es_cuentante': _es_cuentante(request), #ROLES USUARIOS
        'puede_gestionar_usuario': _es_admin(request), #ROLES USUARIOS
        #'puede_gestionar_usuario': _es_admin(request) or _es_cuentante(request),
    }
    return render(request, 'gestion/foto.html', context)

@never_cache
@sesion_requerida
#FUNCION BIENES
def gestionar_bienes(request):
    error = None
    success = None
    #EDITAR
    bien_editar = None
    error_restriccion = None
    usuario_asignado_editar_id = None

    usuario_actual_id = request.session.get('usuario_id')
    es_admin = _es_admin(request)
    es_invitado = _es_invitado(request)
    es_cuentante = _es_cuentante(request)

    #EDITAR
    editar_id = request.GET.get('editar')

    # 1. Bloqueo de escritura/edición para Invitado
    if es_invitado and (request.method == 'POST' or editar_id):#ROL
        error = "Tu rol de Invitado solo permite consultar y listar registro." #ROL
    
    else:
        # 2. Cargar bien a editar (validando propiedad si es Cuentante)
        if editar_id:
            bien_editar = get_object_or_404(Bien, pk=editar_id)
            asignacion_actual = AsignacionBienUsuario.objects.filter(id_bien=bien_editar).first()#ROL

            if es_cuentante and (not asignacion_actual or str(asignacion_actual.id_usuario_id) != str(usuario_actual_id)):#ROL
                error_restriccion = "No tienes permiso para editar un bien que no está asignado a tu usuario."#ROL
                bien_editar = None#ROL

            elif asignacion_actual:
                usuario_asignado_editar_id = asignacion_actual.id_usuario_id

        if request.method == 'POST':

            #ELIMINAR
            eliminar_id = (request.POST.get('eliminar_id')or '').strip()

            # 3. MODO ELIMINAR
            if eliminar_id:

                try:
                    bien_eliminar = get_object_or_404(Bien, pk=eliminar_id)
                    asignacion_del = AsignacionBienUsuario.objects.filter(id_bien=bien_eliminar).delete()#ROL

                    if es_cuentante and (not asignacion_del or str(asignacion_del.id_usuario_id) != str(usuario_actual_id)):#ROL
                        error_restriccion = "No tiene permiso para eliminar un bien asignado a otro usuario"#ROL
                    
                    else:
                        # Borramos primero la relación en asignacion_bien_usuario para evitar IntegrityError
                        AsignacionBienUsuario.objects.filter(id_bien=bien_eliminar).delete()#ROL
                        bien_eliminar.delete()
                        success = "¡Registro eliminado con éxito!"

                        if bien_editar and str(bien_editar.pk) == str(eliminar_id):
                            bien_editar = None

                except (ProtectedError, IntegrityError):
                    error_restriccion = "No se puede eliminar este registro porque está siendo utilizado en otros modulos."
                except Exception as e:
                    error = f"Error al eliminar: {e}"

            # 4. MODO EDITAR Y MODO CREAR
            else:
                # Capturamos los datos según los campos de tu modelo
                id_registro = (request.POST.get('id_bien') or '').strip()
                nombre = (request.POST.get('nombre_bien') or '').strip()
                descripcion = (request.POST.get('descripcion') or '').strip()
                placa = request.POST.get('placa')
                id_ubi = request.POST.get('ubicacion')
                id_est = request.POST.get('estado')
                id_fot = request.POST.get('foto')
                # Si es Admin toma el usuario elegido en el select; si es Cuentante se asigna a sí mismo
                id_usuario_asignado= request.POST.get('id_usuario') if es_admin else usuario_actual_id

                try:
                    if id_registro:
                        bien_obj = get_object_or_404(Bien, pk=id_registro)
                        asignacion_edit = AsignacionBienUsuario.objects.filter(id_bien=bien_obj).first()

                        if es_cuentante and (not asignacion_edit or str(asignacion_edit.id_usuario_id) != str(usuario_actual_id)):
                            error_restriccion = "No tienes permisos para modificar este bien."
                        else:
                            bien_obj.nombre_bien = nombre
                            bien_obj.descripcion = descripcion
                            bien_obj.placa = placa                
                            bien_obj.id_ubicacion_id = id_ubi
                            bien_obj.id_estado_id = id_est
                            bien_obj.id_foto_id = id_fot or None
                            bien_obj.save()

                            # Actualizar o crear asignación si es Admin y seleccionó usuario
                            if es_admin:
                                AsignacionBienUsuario.objects.filter(id_bien=bien_obj).delete()
                                if id_usuario_asignado:
                                    AsignacionBienUsuario.objects.create(
                                        id_bien_id=bien_obj.pk,
                                        id_usuario_id=id_usuario_asignado
                                    )
                                    usuario_asignado_editar_id = int(id_usuario_asignado)

                            success = "¡Bien actualizada con éxito!"
                            bien_editar = None

                    # MODO CREAR
                    else:            
                        # Usamos los nombres exactos de los campos ForeignKey 
                        nuevo_bien = Bien.objects.create(
                            nombre_bien=nombre,
                            descripcion=descripcion,
                            placa=placa,
                            id_ubicacion_id=id_ubi,
                            id_estado_id=id_est,
                            id_foto_id=id_fot
                        )

                        if id_usuario_asignado:
                            AsignacionBienUsuario.objects.create(
                                id_bien_id=nuevo_bien.pk,
                                id_usuario_id=id_usuario_asignado
                            )
                        success = "¡Bien registrado con éxito!"

                except Exception as e:
                    error = f"Error técnico al registra el bien: {e}"

    # 5. CONSULTA FILTRADA SEGÚN ROL
    if es_cuentante:
        ids_asignados = AsignacionBienUsuario.objects.filter(
            id_usuario_id=usuario_actual_id
        ).values_list('id_bien_id',flat=True)
        bienes = Bien.objects.filter(pk__in=ids_asignados)
    else:
        bienes = Bien.objects.all()

    # Consultas para los selects y la tabla resumen
    #bienes = Bien.objects.all()
    ubicaciones = Ubicacion.objects.all()
    estados = Estado.objects.all()
    fotos = Foto.objects.all()
    usuarios_lista = Usuario.objects.all()

    # Mapear {id_bien: nombre_usuario} para mostrarlo fácilmente en la tabla
    asignaciones = AsignacionBienUsuario.objects.select_related('id_usuario').filter(id_bien__in=bienes)
    mapa_usuarios = {a.id_bien_id: a.id_usuario.nombre_usuario for a in asignaciones}

    for b in bienes:
        b.usuario_asignado_nombre = mapa_usuarios.get(b.pk,"Sin asignar")

    context = {
        'bienes': bienes,
        'bien_editar': bien_editar,
        'usuario_asignado_editar_id': usuario_asignado_editar_id,
        'usuarios_lista': usuarios_lista,
        'ubicaciones': ubicaciones,
        'estados': estados,
        'fotos': fotos,
        'error': error,
        'success': success,
        'error_restriccion': error_restriccion,
        'nombre_usuario': request.session.get('nombre_usuario', 'Usuario'),
        'rol_usuario': request.session.get('rol','Invitado'),
        'es_admin': es_admin,
        'es_invitado': es_invitado,
        'es_cuentante': es_cuentante,
        'puede_gestionar_usuario': es_admin or es_cuentante,
    }

    return render(request, 'gestion/bienes.html', context)                       

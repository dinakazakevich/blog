# frozen_string_literal: true

# Publishes every note in published/ as a blog post, written the way Obsidian saves it.
# Title and address come from the file name and the date from the first commit, unless
# the note has `title`, `slug` or `date` properties.
require "open3"

module Obsidian
  FOLDER = "published"
  # Code is matched first so that nothing inside it is changed.
  CODE = /^(?<fence>`{3,}|~{3,}).*?^\k<fence>[`~]*\s*$|(?<tick>`+)(?!`)[^\n]+?(?<!`)\k<tick>(?!`)/m.freeze

  LABEL = /\[(?:\\.|\[[^\[\]]*\]|[^\[\]])*\]/.freeze # [text], [text with [brackets]]

  module_function

  def read_posts(site)
    Dir.glob("#{FOLDER}/**/*.md", :base => site.source).sort.filter_map do |relative|
      doc = Jekyll::Document.new(site.in_source_dir(relative), :site => site, :collection => site.posts)
      name = File.basename(relative, ".md").strip
      own = front_matter(doc.path, relative)
      doc.data["date"] = first_commit(site, relative) unless own["date"]
      doc.read
      doc.data["title"] = (own["title"] || name).to_s
      doc.data["slug"] = Jekyll::Utils.slugify((own["slug"] || name).to_s)
      doc.data["layout"] ||= "post"
      doc.data["draft"] = false # Jekyll calls anything outside _posts a draft, which hides it from the feed
      doc.data["render_with_liquid"] = false # notes may show {{ }} as text
      doc.data["note"] = name
      doc if site.publisher.publish?(doc)
    end
  end

  # When the note was first committed, or now if it has not been.
  def first_commit(site, relative)
    log, = Open3.capture2("git", "-C", site.source, "log", "--follow", "--diff-filter=A", "--format=%aI", "--", relative, :err => File::NULL)
    log.empty? ? site.time : Time.parse(log.lines.last)
  end

  def front_matter(path, relative)
    SafeYAML.load(File.read(path, :encoding => "bom|utf-8")[/\A---\s*\n(.*?)^---\s*$/m, 1] || "") || {}
  rescue Psych::SyntaxError => e
    raise Jekyll::Errors::FatalException, "#{relative}: the properties at the top are not valid (#{e.message})"
  end

  class Converter
    def initialize(site)
      @site = site
      @posts = site.posts.docs.to_h { |doc| [doc.data["note"].to_s.downcase, doc] }
      @files = Dir.glob("#{FOLDER}/**/*.*", :base => site.source).reject { |f| f.end_with?(".md") }
      @used = Set.new
    end

    def convert(doc)
      @doc = doc
      text = doc.content
      parts = []
      last = 0
      text.scan(CODE) do
        match = Regexp.last_match
        parts << prose(text[last...match.begin(0)]) << match[0]
        last = match.end(0)
      end
      (parts << prose(text[last..])).join
    end

    private

    def prose(text)
      text = text.gsub(/%%.*?%%/m, "")
      text = text.gsub(/!\[\[([^\[\]]+)\]\]/) { embed(Regexp.last_match(1)) }
      text = text.gsub(/\[\[([^\[\]]+)\]\]/) { link(Regexp.last_match(1)) }
      text = text.gsub(/(!#{LABEL}\()(?!\w+:|\/)<?([^)>]+?)>?\)/) { "#{Regexp.last_match(1)}#{file_url(Regexp.last_match(2))})" }
      text = text.gsub(/(?<!!)(#{LABEL}\()(?!\w+:|\/|#)<?([^)>]+?\.md)(#[^)>]*)?>?\)/) { markdown_link(Regexp.last_match) }
      text = text.gsub(/==(?=\S)([^=\n]+?)(?<=\S)==/, '<mark>\1</mark>')
      text.gsub(/^> \[!(\w+)\][+-]?[ \t]*(.*)$/) do
        kind, title = Regexp.last_match.captures
        "> **#{title.empty? ? kind.capitalize : title}**\n>"
      end
    end

    def embed(target)
      name, *options = target.split(/\\?\|/).map(&:strip)
      unless File.extname(name).match?(/\A\.(png|jpe?g|gif|svg|webp|avif|bmp)\z/i)
        warn_about("![[#{target}]] embeds something other than an image, so it became a link")
        return link(target)
      end

      size = options.find { |o| o.match?(/\A\d+(x\d+)?\z/) }
      alt = CGI.escapeHTML((options - [size]).first || "")
      width, height = size.to_s.split("x")
      attributes = [(%(width="#{width}") if width), (%(height="#{height}") if height)].compact.map { |a| " #{a}" }.join
      url = file_url(name)
      image = %(<img src="#{url}" alt="#{alt}"#{attributes}>)
      size ? %(<a class="full-size" href="#{url}">#{image}</a>) : image
    end

    def link(target)
      address, label = target.split(/\\?\|/, 2).map(&:strip)
      note, heading = address.split("#", 2)
      heading = heading&.split("#")&.last # [[Note#Part#Detail]] means Detail
      heading = nil if heading.to_s.start_with?("^") # paragraph links open the post itself
      label ||= note.empty? ? heading : File.basename(note)
      return "[#{label}](##{Obsidian.heading_id(heading)})" if note.empty? && heading
      return "[#{label}](#{file_url(note)})" if File.extname(note).match?(/\A\.(?!md\z)[a-z]\w{1,4}\z/i) && find_file(note)

      url = note_url(note)
      return label unless url

      "[#{label}](#{url}#{"##{Obsidian.heading_id(heading)}" if heading})"
    end

    def markdown_link(match)
      url = note_url(CGI.unescape(match[2].gsub("+", "%2B")))
      return match[1][/\[(.*)\]/, 1] unless url

      "#{match[1]}#{url}#{match[3]})"
    end

    def note_url(note)
      found = @posts[File.basename(note, ".md").downcase]
      return @site.baseurl.to_s + found.url if found

      warn_about("links to the note '#{note}', which is not published, so it became plain text")
      nil
    end

    # Obsidian writes a file name, a path from the vault or a path from the note.
    def find_file(name)
      wanted = Addressable::URI.unencode(name).sub(%r!\A(\.\.?/)+!, "").downcase
      [wanted, File.basename(wanted)].each do |ending|
        found = @files.select { |f| f.downcase.end_with?("/#{ending}") }
        return found.first if found.one?
        fail_build("uses #{name}, but there are several: #{found.join(", ")}") if found.any?
      end
      nil
    end

    def file_url(name)
      file = find_file(name) || fail_build("uses #{name}. Move that file into the #{FOLDER} folder too")
      if @used.add?(file)
        @site.static_files << Jekyll::StaticFile.new(@site, @site.source, File.dirname(file), File.basename(file))
      end
      "#{@site.baseurl}/#{Jekyll::URL.escape_path(file)}"
    end

    def fail_build(message)
      raise Jekyll::Errors::FatalException, "#{@doc.relative_path} #{message}"
    end

    def warn_about(message)
      Jekyll.logger.warn "Obsidian:", "#{@doc.relative_path} #{message}"
    end
  end

  # The first paragraph as plain text, for the feed and search engines.
  def summary(site, markdown)
    html = site.find_converter_instance(Jekyll::Converters::Markdown).convert(markdown)
    text = CGI.unescapeHTML(html[%r!<p>(.*?)</p>!m, 1].to_s.gsub(/<[^>]+>/, "")).split.join(" ")
    text.length > 200 ? "#{text[0, 200].sub(/\s\S*\z/, "")}…" : text
  end

  def heading_id(text)
    Jekyll::Utils.slugify(text.gsub(/<[^>]+>/, ""))
  end
end

Jekyll::Hooks.register :site, :post_read do |site|
  site.posts.docs.concat(Obsidian.read_posts(site)).sort!
  clash = site.posts.docs.group_by(&:url).find { |_, docs| docs.size > 1 }
  raise Jekyll::Errors::FatalException, "Same address for #{clash.last.map(&:relative_path).join(" and ")}" if clash

  converter = Obsidian::Converter.new(site)
  site.posts.docs.each do |doc|
    doc.content = converter.convert(doc)
    doc.data["excerpt"] ||= Obsidian.summary(site, doc.content)
  end
end

# CommonMark leaves headings without ids, which [[#Heading]] links need.
Jekyll::Hooks.register :documents, :post_convert do |doc|
  doc.content = doc.content.gsub(%r!<h([1-6])>(.*?)</h\1>!m) { %(<h#{$1} id="#{Obsidian.heading_id($2)}">#{$2}</h#{$1}>) }
end
